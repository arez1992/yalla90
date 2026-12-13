"""Allowlisted official provider endpoints with bounded secret-free errors."""
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request
import json
import os
import re

from cryptography.fernet import Fernet, InvalidToken

from .core import Issue, PROVIDERS

BASE = {"openai":"https://api.openai.com/v1", "gemini":"https://generativelanguage.googleapis.com/v1beta"}


class ProviderError(RuntimeError):
    def __init__(self, message, *, category="provider_error", usage=None, detail=None):
        super().__init__(message)
        self.category=category
        self.usage=usage
        self.detail=detail


# Binding this request policy into approvals invalidates proposals for the old wire format.
OPENAI_MINI_REASONING_EFFORT = "low"
GEMINI_FREE_MODEL = "gemini-3.5-flash-lite"
GEMINI_FREE_PROMPT = (
    'Return a JSON object with short string fields "action" and "risk". '
    "Give generic advice on reviewing a fictional operational checklist with no supplied data. "
    "Avoid specific people, organizations, figures, or external actions."
)
GEMINI_FREE_THINKING_LEVEL = "minimal"



def cipher():
    try:
        return Fernet(os.environ["CORPORATE_ENCRYPTION_KEY"].encode())
    except (KeyError, ValueError):
        raise Issue("Corporate encryption key unavailable",503) from None


def encrypt(value):
    if not isinstance(value,str) or not 12 <= len(value) <= 512 or not value.isascii() or any(c.isspace() for c in value):
        raise Issue("Invalid credential format")
    return cipher().encrypt(value.encode()).decode()


def decrypt(value):
    if not value:
        raise Issue("Provider credential is missing",409)
    try:
        return cipher().decrypt(value.encode()).decode()
    except InvalidToken:
        raise Issue("Credential could not be decrypted",503) from None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def call(provider,key,path,body=None,timeout=12):
    if provider not in PROVIDERS:
        raise ProviderError("unknown provider")
    hdr = {"Content-Type":"application/json"}
    if provider=="openai":
        hdr["Authorization"]="Bearer "+key
    else:
        hdr["x-goog-api-key"]=key
    req = Request(BASE[provider]+path, data=json.dumps(body).encode() if body is not None else None, headers=hdr)
    try:
        with build_opener(NoRedirect()).open(req,timeout=timeout) as res:
            raw=res.read(262145)
            if len(raw)>262144:
                raise ProviderError("response exceeded size limit",category="response_too_large")
            return json.loads(raw)
    except HTTPError as error:
        category={400:"request_rejected",401:"authentication_rejected",403:"authentication_rejected",
                  404:"model_unavailable",429:"quota_exhausted" if provider=="gemini" else "rate_limited"}.get(error.code,"provider_http_error")
        detail=None
        try:      # the provider's own explanation (never contains our key), for the owner
            body=json.loads(error.read(4096) or b"{}")
            info=body.get("error") if isinstance(body,dict) else None
            if isinstance(info,dict):
                detail=re.sub(r"sk-[A-Za-z0-9_-]{6,}|AIza[0-9A-Za-z_-]{10,}","[key]",str(info.get("message") or info.get("status") or ""))[:240]
        except (OSError,ValueError,AttributeError):
            pass
        raise ProviderError("Provider HTTP request failed",category=category,detail=detail) from None
    except (TimeoutError, URLError) as error:
        timed_out=isinstance(error,TimeoutError) or isinstance(getattr(error,"reason",None),TimeoutError)
        raise ProviderError("Provider unavailable",category="timeout" if timed_out else "network_error") from None
    except OSError:
        raise ProviderError("Provider unavailable",category="network_error") from None
    except ValueError:
        raise ProviderError("Provider returned invalid JSON",category="malformed_response") from None


def verify_model(provider,key,model_id):
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}",model_id):
        raise ProviderError("invalid model identifier")
    result=call(provider,key,"/models/"+model_id)
    if not isinstance(result,dict):
        raise ProviderError("unexpected model response")
    identity=result.get("id") if provider=="openai" else result.get("name")
    if identity not in (model_id,"models/"+model_id):
        raise ProviderError("model access not verified")
    if provider=="gemini" and "generateContent" not in result.get("supportedGenerationMethods",[]):
        raise ProviderError("model generation capability not verified")


def test(provider,key):
    result=call(provider,key,"/models" if provider=="openai" else "/models?pageSize=1")
    if not isinstance(result,dict) or not isinstance(result.get("data" if provider=="openai" else "models"),list):
        raise ProviderError("unexpected connection response")


def openai_result(response, *, reasoning):
    counts=None
    try:
        if not isinstance(response,dict):
            raise TypeError
        usage=response.get("usage")
        if isinstance(usage,dict):
            output_details=usage.get("output_tokens_details") or {}
            input_details=usage.get("input_tokens_details") or {}
            counts={"input":usage.get("input_tokens"),"output":usage.get("output_tokens"),
                    "cached":input_details.get("cached_tokens",0),
                    "thinking":output_details.get("reasoning_tokens",None if reasoning else 0)}
    except (AttributeError,TypeError):
        raise ProviderError("Unexpected usage metadata",category="invalid_usage") from None

    status=response.get("status")
    if status=="incomplete":
        details=response.get("incomplete_details")
        reason=details.get("reason") if isinstance(details,dict) else None
        category={"max_output_tokens":"incomplete_output_limit","content_filter":"incomplete_content_filter"}
        raise ProviderError("OpenAI response incomplete",category=category.get(reason,"incomplete_response") if isinstance(reason,str) else "incomplete_response",
                            usage=counts)
    if status in ("failed","cancelled","queued","in_progress"):
        raise ProviderError("OpenAI response did not complete",category="response_not_completed",usage=counts)
    if status!="completed":
        raise ProviderError("OpenAI response status missing or invalid",category="malformed_response",usage=counts)
    try:
        parts=[part for row in response["output"] if row.get("type")=="message" for part in row["content"]]
        if any(part.get("type")=="refusal" for part in parts):
            raise ProviderError("OpenAI refused the request",category="response_refused",usage=counts)
        raw="".join(part["text"] for part in parts if part.get("type")=="output_text")
    except (AttributeError,KeyError,TypeError):
        raise ProviderError("Invalid OpenAI output",category="malformed_output",usage=counts) from None
    if not raw.strip():
        raise ProviderError("OpenAI did not return text",category="empty_output",usage=counts)
    return raw,counts


def generate(provider,key,model,prompt):
    name=model["model_id"]
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}",name):
        raise ProviderError("invalid model identifier")
    limit=model["output_limit"]
    if provider=="openai":
        body={"model":name,"input":prompt,"max_output_tokens":limit,"store":False}
        if name=="gpt-5-mini" or "reasoning" in model.get("capabilities",[]):
            body["reasoning"]={"effort":OPENAI_MINI_REASONING_EFFORT}
        return openai_result(call(provider,key,"/responses",body,timeout=90),
                             reasoning=name=="gpt-5-mini" or "reasoning" in model.get("capabilities",[]))
    if name==GEMINI_FREE_MODEL and prompt!=GEMINI_FREE_PROMPT:
        raise ProviderError("Only the generic Gemini Free Tier prompt is allowed",category="free_prompt_rejected")
    thinking=({"thinkingLevel":GEMINI_FREE_THINKING_LEVEL} if name==GEMINI_FREE_MODEL
              else {"thinkingBudget":model["thinking_limit"]})
    try:
        response=call(provider,key,f"/models/{name}:generateContent",
                      {"contents":[{"parts":[{"text":prompt}]}],
                       "generationConfig":{"maxOutputTokens":limit-model["thinking_limit"],"responseMimeType":"application/json",
                                           "thinkingConfig":thinking}})
        usage=response["usageMetadata"]
        thinking=usage.get("thoughtsTokenCount",0)
        counts={"input":usage["promptTokenCount"],"output":usage.get("candidatesTokenCount",0)+thinking,
                "cached":usage.get("cachedContentTokenCount",0),"thinking":thinking}
    except (KeyError,IndexError,TypeError):
        raise ProviderError("Provider usage unavailable",category="invalid_usage") from None
    try:
        candidate=response["candidates"][0]
        if name==GEMINI_FREE_MODEL and candidate.get("finishReason")!="STOP":
            category="incomplete_output_limit" if candidate.get("finishReason")=="MAX_TOKENS" else "response_not_completed"
            raise ProviderError("Gemini response did not complete",category=category,usage=counts)
        chunks=[part["text"] for part in candidate["content"]["parts"] if not part.get("thought")]
        return "".join(chunks),counts
    except (KeyError,IndexError,TypeError,AttributeError):
        raise ProviderError("Invalid provider output",category="malformed_output",usage=counts) from None


def search_photos(provider, key, model, prompt):
    """Return only provider-attributed discovery URLs and usage, never inferred photo metadata."""
    if provider=="gemini":
        result=call(provider,key,f"/models/{model}:generateContent",{
            "contents":[{"parts":[{"text":prompt}]}],
            "tools":[{"google_search":{}}],
            "generationConfig":{"maxOutputTokens":256,"thinkingConfig":{"thinkingBudget":0}},
        })
        try:
            candidate=result["candidates"][0]
            grounding=candidate["groundingMetadata"]
            if not isinstance(grounding.get("webSearchQueries"),list) or not any(grounding["webSearchQueries"]):
                raise KeyError("Search evidence missing")
            usage=result["usageMetadata"]
            output=usage["candidatesTokenCount"]
            thinking=usage.get("thoughtsTokenCount",0)
            counts={"input":usage["promptTokenCount"],"output":output+thinking,
                    "cached":usage.get("cachedContentTokenCount",0),"thinking":thinking}
            return [item["web"]["uri"] for item in grounding["groundingChunks"] if "web" in item],counts
        except (IndexError, KeyError, TypeError):
            raise ProviderError("Gemini search response could not be verified",category="malformed_output") from None
    result=call(provider,key,"/responses",{
        "model":model,"input":prompt,"tools":[{"type":"web_search","search_context_size":"low"}],
        "tool_choice":"required","max_tool_calls":1,"max_output_tokens":256,"store":False,
    })
    _,counts=openai_result(result,reasoning=False)
    try:
        outputs=result["output"]
        searches=[item for item in outputs if item["type"]=="web_search_call"]
        if len(searches)!=1 or searches[0].get("status")!="completed":
            raise ValueError
        return [item["url"] for row in outputs if row["type"]=="message"
                for part in row["content"] for item in part.get("annotations",[])
                if item.get("type")=="url_citation"],counts
    except (KeyError, TypeError, ValueError):
        raise ProviderError("OpenAI search response could not be verified",category="malformed_output",usage=counts) from None
