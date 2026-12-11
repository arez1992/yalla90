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
    pass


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


def call(provider,key,path,body=None):
    if provider not in PROVIDERS:
        raise ProviderError("unknown provider")
    hdr = {"Content-Type":"application/json"}
    if provider=="openai":
        hdr["Authorization"]="Bearer "+key
    else:
        hdr["x-goog-api-key"]=key
    req = Request(BASE[provider]+path, data=json.dumps(body).encode() if body is not None else None, headers=hdr)
    try:
        with build_opener(NoRedirect()).open(req,timeout=12) as res:
            raw=res.read(262145)
            if len(raw)>262144:
                raise ProviderError("response exceeded size limit")
            return json.loads(raw)
    except HTTPError as error:
        raise ProviderError("authentication rejected" if error.code in (401,403) else
                            "provider rate limited" if error.code==429 else "provider request failed") from None
    except (URLError,OSError,ValueError):
        raise ProviderError("provider unavailable") from None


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


def generate(provider,key,model,prompt):
    name=model["model_id"]
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}",name):
        raise ProviderError("invalid model identifier")
    limit=model["output_limit"]
    try:
        if provider=="openai":
            response=call(provider,key,"/responses",{"model":name,"input":prompt,"max_output_tokens":limit,"store":False})
            chunks=[part["text"] for row in response["output"] if row.get("type")=="message"
                    for part in row.get("content",[]) if part.get("type")=="output_text"]
            usage=response["usage"]
            counts={"input":usage["input_tokens"],"output":usage["output_tokens"],
                    "cached":usage.get("input_tokens_details",{}).get("cached_tokens",0),
                    "thinking":usage.get("output_tokens_details",{}).get("reasoning_tokens",0)}
        else:
            response=call(provider,key,f"/models/{name}:generateContent",
                          {"contents":[{"parts":[{"text":prompt}]}],
                           "generationConfig":{"maxOutputTokens":limit-model["thinking_limit"],"responseMimeType":"application/json",
                                              "thinkingConfig":{"thinkingBudget":model["thinking_limit"]}}})
            chunks=[part["text"] for part in response["candidates"][0]["content"]["parts"] if not part.get("thought")]
            usage=response["usageMetadata"]
            thinking=usage.get("thoughtsTokenCount",0)
            counts={"input":usage["promptTokenCount"],"output":usage.get("candidatesTokenCount",0)+thinking,
                    "cached":usage.get("cachedContentTokenCount",0),"thinking":thinking}
        return "".join(chunks), counts
    except (KeyError,IndexError,TypeError):
        raise ProviderError("response or token accounting unavailable") from None
