"""Fixed provider transports. Runtime opt-in is enforced by the workflow caller."""
from base64 import b64encode
from datetime import timedelta
import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, Request

from .core import clock, instant
from .providers import NoRedirect

GRAPH = "https://graph.facebook.com/v23.0"
BUFFER = "https://api.buffer.com"


class DeliveryError(RuntimeError):
    """An error after dispatch is ambiguous unless a rejection is positively known."""
    def __init__(self, message, *, retry=None, code=None):
        super().__init__(message)
        self.retry = retry
        self.code = code


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_:-]{1,120}",value):
        raise DeliveryError("Invalid provider identifier")
    return value


def request(url, secret, body=None, *, form=False):
    headers={"Authorization":"Bearer "+secret,"Accept":"application/json"}
    data=None
    if body is not None:
        headers["Content-Type"]="application/x-www-form-urlencoded" if form else "application/json"
        data=(urlencode(body) if form else json.dumps(body)).encode()
    try:
        with build_opener(NoRedirect()).open(Request(url,data=data,headers=headers),timeout=12) as response:
            raw=response.read(262145)
        if len(raw)>262144:
            raise DeliveryError("Provider response exceeded limit")
        value=json.loads(raw)
        if url==BUFFER and isinstance(value,dict) and isinstance(value.get("errors"),list) and value["errors"]:
            codes={item.get("extensions",{}).get("code") for item in value["errors"]
                   if isinstance(item,dict) and isinstance(item.get("extensions"),dict)
                   and isinstance(item["extensions"].get("code"),str)}
            category=next((code for provider_code,code in (
                ("RATE_LIMIT_EXCEEDED","rate_limited"),("UNAUTHORIZED","authentication"),
                ("FORBIDDEN","permission"),("GRAPHQL_VALIDATION_FAILED","graphql_validation"),
            ) if provider_code in codes),"graphql_error")
            raise DeliveryError("Buffer GraphQL request failed",code=category)
        if not isinstance(value,dict) or value.get("errors") or value.get("error"):
            raise DeliveryError("Provider reported an error")
        return value
    except HTTPError as error:
        if error.code==429:
            delay=error.headers.get("Retry-After","")
            # Don't infer that a write was rejected from an unknown response format.
            if delay.isascii() and delay.isdecimal() and 0<int(delay)<=3600:
                raise DeliveryError("Provider rejected for rate limit",retry=max(30,int(delay)),code="rate_limited") from None
        code={401:"authentication",403:"permission",429:"rate_limited"}.get(error.code,"http_error")
        raise DeliveryError("Provider response could not be confirmed",code=code) from None
    except (URLError, OSError) as error:
        timeout=isinstance(error,TimeoutError) or isinstance(getattr(error,"reason",None),TimeoutError)
        raise DeliveryError("Provider response could not be confirmed",code="timeout" if timeout else "network") from None
    except (ValueError,TypeError):
        raise DeliveryError("Provider response could not be confirmed",code="invalid_response") from None


def graph(secret,path,params=None,body=None):
    return request(GRAPH+path+("?" + urlencode(params) if params else ""),secret,body,form=True)


def gql(secret, query):
    response=request(BUFFER,secret,{"query":query})
    if not isinstance(response.get("data"),dict):
        raise DeliveryError("Buffer response unavailable")
    return response["data"]


def inspect(platform, account, organization, secret):
    if platform=="buffer":
        orgs=gql(secret,"query { account { organizations { id name } } }").get("account",{}).get("organizations",[])
        organizations=[{"id":safe_id(x["id"]),"name":str(x.get("name",""))[:120]} for x in orgs]
        if not organization and len(organizations)==1:
            organization=organizations[0]["id"]
        channels=[]
        if organization:
            if organization not in {x["id"] for x in organizations}:
                raise DeliveryError("Organization is not accessible")
            query="query { channels(input:{organizationId:"+json.dumps(safe_id(organization))+"}){id name service isQueuePaused isDisconnected isLocked allowedActions} }"
            channels=[{"id":safe_id(x["id"]),"name":str(x.get("name",""))[:120],"paused":x.get("isQueuePaused") is True,
                       "disconnected":x.get("isDisconnected") is True, "locked":x.get("isLocked") is True,
                       "may_schedule":"scheduleUpdates" in (x.get("allowedActions") or [])}
                      for x in (gql(secret,query).get("channels") or []) if str(x.get("service","")).lower()=="tiktok"]
        if not account and len(channels)==1:
            account=channels[0]["id"]
        selected=next((x for x in channels if x["id"]==account),None)
        return {"account":account,"organization":organization,"name":selected["name"] if selected else None,
                "organizations":organizations[:20],"channels":channels[:40],
                "identity":"verified" if selected and not selected["disconnected"] else "unverified",
                "permissions":"unverified","expires":None,"publishing":"unverified",
                "scheduling":("unavailable" if selected and any(selected[k] for k in ("paused","disconnected","locked"))
                              else "permission reported; delivery unverified" if selected and selected["may_schedule"] else "unverified"),
                "analytics":"unverified"}
    if platform=="facebook":
        # A Page token commonly resolves /me to its Page. Check explicit ID against that binding.
        row=graph(secret,"/me",{"fields":"id,name,category"})
        if not row.get("category") or not row.get("id") or account and str(row["id"])!=account:
            raise DeliveryError("Credential does not identify the selected Page")
        account=safe_id(str(row["id"]))
        name=row.get("name")
    else:
        if not account:
            raise DeliveryError("Enter the linked professional account ID")
        # Facebook Page tokens bind the professional Instagram account through the Page.
        page=graph(secret,"/me",{"fields":"id,instagram_business_account"})
        linked=page.get("instagram_business_account") or {}
        if str(linked.get("id"))!=account:
            raise DeliveryError("Instagram account is not linked to the credential Page")
        row=graph(secret,"/"+safe_id(account),{"fields":"id,username"})
        if str(row.get("id"))!=account or not row.get("username"):
            raise DeliveryError("Professional account identity could not be verified")
        name=row.get("username")
    granted=set()
    try:
        granted={r.get("permission") for r in graph(secret,"/me/permissions").get("data",[])
                 if r.get("status")=="granted"}
    except DeliveryError:
        pass
    # Page tokens can be inspected using the same valid token as the
    # authorization credential. Never infer grants from identity alone.
    expires=None
    try:
        debug=graph(secret,"/debug_token",{"input_token":secret}).get("data") or {}
        if isinstance(debug,dict) and debug.get("is_valid") is True:
            scopes={s for s in debug.get("scopes",[]) if isinstance(s,str)}
            for entry in debug.get("granular_scopes",[]):
                scope=entry.get("scope")
                targets=entry.get("target_ids") or []
                if targets and scope in {"pages_manage_posts","pages_read_engagement","read_insights","pages_read_user_content"}:
                    target=account if platform=="facebook" else str(page.get("id"))
                    if target not in {str(t) for t in targets}:
                        scopes.discard(scope)
                if targets and platform=="instagram" and scope in {"instagram_basic","instagram_content_publish","instagram_manage_insights","instagram_manage_comments"}:
                    if account not in {str(t) for t in targets}:
                        scopes.discard(scope)
            granted=scopes
            expiry=debug.get("expires_at")
            if type(expiry) is int and expiry>0:
                from datetime import datetime, timezone
                expires=datetime.fromtimestamp(expiry,timezone.utc).isoformat()
    except (DeliveryError,ValueError,OverflowError,TypeError):
        pass
    publish_scopes=({"pages_manage_posts","pages_read_engagement"} if platform=="facebook" else
                    {"instagram_basic","instagram_content_publish","pages_read_engagement"})
    metrics_scopes=({"read_insights","pages_read_engagement"} if platform=="facebook" else
                    {"instagram_basic","instagram_manage_insights"})
    return {"account":account,"organization":None,"name":str(name or "")[:120],"identity":"verified",
            "permissions":sorted(x for x in granted if isinstance(x,str)),"expires":expires,
            "publishing":"verified" if publish_scopes<=granted else "unverified",
            "analytics":"verified" if metrics_scopes<=granted else "unverified",
            "scheduling":"local queue",
            "comments":"verified" if ("instagram_manage_comments" if platform=="instagram" else "pages_read_user_content") in granted else "unverified"}


def upload_buffer_video(secret, organization, filename, video):
    """Use Buffer's one-request tus creation endpoint for a validated MP4."""
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.mp4", filename) or not 1024 <= len(video) <= 64 * 1024**2:
        raise DeliveryError("Invalid Buffer video")
    metadata = ",".join(f"{key} {b64encode(value.encode()).decode()}" for key, value in (
        ("filename", filename), ("organizationId", safe_id(organization)),
    ))
    req = Request("https://uploads.buffer.com/uploads", data=video, headers={
        "Authorization": "Bearer " + secret,
        "Accept": "application/json",
        "Tus-Resumable": "1.0.0",
        "Content-Type": "application/offset+octet-stream",
        "Upload-Length": str(len(video)),
        "Upload-Metadata": metadata,
    })
    try:
        with build_opener(NoRedirect()).open(req, timeout=45) as response:
            if response.status != 201:
                raise DeliveryError("Buffer upload could not be confirmed",code="unexpected_status")
            raw = response.read(65537)
        asset = json.loads(raw) if len(raw) <= 65536 else None
        if not isinstance(asset, dict) or asset.get("status") != "ready" or asset.get("type") != "video":
            raise DeliveryError("Buffer video is not ready",code="asset_not_ready")
        return safe_id(asset.get("id"))
    except HTTPError as error:
        code={400:"upload_headers_rejected",401:"authentication",403:"permission",413:"size_limit",
              415:"unsupported_media",422:"unreadable_media",429:"rate_limited"}.get(error.code,"http_error")
        raise DeliveryError("Buffer upload rejected",code=code) from None
    except (URLError,OSError) as error:
        timeout=isinstance(error,TimeoutError) or isinstance(getattr(error,"reason",None),TimeoutError)
        raise DeliveryError("Buffer upload could not be confirmed",code="timeout" if timeout else "network") from None
    except ValueError:
        raise DeliveryError("Buffer upload response is invalid",code="invalid_response") from None


def create_buffer_draft(secret, channel, caption, asset):
    query = ("mutation { createPost(input:{channelId:" + json.dumps(safe_id(channel)) +
             ",text:" + json.dumps(caption) +
             ",schedulingType:automatic,mode:addToQueue,saveToDraft:true,assets:[{video:{id:" +
             json.dumps(safe_id(asset)) + "}}]}){__typename ... on PostActionSuccess{post{id}}} }")
    response = gql(secret, query).get("createPost") or {}
    kind=response.get("__typename")
    if kind!="PostActionSuccess":
        code={"InvalidInputError":"invalid_draft","UnauthorizedError":"permission",
              "NotFoundError":"target_not_found","LimitReachedError":"rate_limited",
              "UnexpectedError":"provider_error","RestProxyError":"provider_error"}.get(
                  kind if isinstance(kind,str) else None,"invalid_response")
        raise DeliveryError("Buffer draft creation could not be confirmed",code=code)
    return safe_id((response.get("post") or {}).get("id"))


def verify_buffer_draft(secret, channel, reference, caption):
    row = buffer_post(secret, reference, "id status channelId text dueAt sentAt externalLink")
    return confirm_buffer_draft(row, channel, reference, caption)


def confirm_buffer_draft(row, channel, reference, caption):
    if (row.get("id"), row.get("channelId"), row.get("text"), row.get("status")) != (
        reference, channel, caption, "draft"
    ) or any(field not in row or row[field] is not None for field in ("dueAt", "sentAt", "externalLink")):
        raise DeliveryError("Unpublished Buffer draft could not be confirmed",code="draft_state_mismatch")
    return {"id": reference, "status": "draft"}


def find_buffer_draft(secret, organization, channel, since, caption):
    query=("query { posts(first:50,input:{organizationId:"+json.dumps(safe_id(organization))+
           ",filter:{channelIds:["+json.dumps(safe_id(channel))+"],startDate:"+json.dumps(instant(since))+
           "}}){pageInfo{hasNextPage} edges{node{id status channelId text createdAt dueAt sentAt externalLink}}} }")
    result=gql(secret,query).get("posts") or {}
    if (result.get("pageInfo") or {}).get("hasNextPage") is not False or not isinstance(result.get("edges"),list):
        raise DeliveryError("Buffer reconciliation requires a complete result",code="search_incomplete")
    matches=[]
    for edge in result["edges"]:
        row=edge["node"]
        if row["channelId"]==channel and row["text"]==caption and instant(row["createdAt"])>=instant(since):
            matches.append(row)
    if not matches:
        return {"status":"unresolved"}
    if len(matches)!=1:
        raise DeliveryError("Matching Buffer posts are ambiguous",code="multiple_matches")
    row=matches[0]
    return confirm_buffer_draft(row,channel,safe_id(row["id"]),caption)


def buffer_post(secret, reference, fields):
    return gql(secret, "query { post(input:{id:" + json.dumps(safe_id(reference)) +
               "}){" + fields + "} }").get("post") or {}


def publish(platform, account, secret, post, origin):
    account=safe_id(account)
    caption=post["caption"]
    media=post.get("media")
    if platform=="facebook":
        if media:
            response=graph(secret,"/"+account+"/photos",body={"url":origin+"/"+media["path"],"caption":caption})
            return {"id":safe_id(response.get("post_id") or response.get("id")),"stage":"submitted"}
        response=graph(secret,"/"+account+"/feed",body={"message":caption})
        return {"id":safe_id(response.get("id")),"stage":"submitted"}
    if platform=="instagram":
        response=graph(secret,"/"+account+"/media",body={"image_url":origin+"/"+media["path"],"caption":caption})
        # Persist the container ID before attempting media_publish, so a restart can reconcile.
        return {"id":safe_id(response.get("id")),"stage":"container"}
    due=post["due"]
    if instant(due)<=instant((clock()+timedelta(minutes=1)).isoformat()):
        raise DeliveryError("Buffer scheduling window expired")
    query=("mutation { createPost(input:{channelId:"+json.dumps(account)+",text:"+json.dumps(caption)+
           ",schedulingType:automatic,mode:customScheduled,dueAt:"+json.dumps(due)+
           ",assets:[{video:{id:"+json.dumps(safe_id(media["buffer_asset"]))+
           "}}]}){... on PostActionSuccess{post{id}} ... on MutationError{__typename}} }")
    response=gql(secret,query).get("createPost") or {}
    return {"id":safe_id((response.get("post") or {}).get("id")),"stage":"submitted"}


def advance_instagram(account,secret,container):
    response=graph(secret,"/"+safe_id(container),{"fields":"status_code"})
    phase=response.get("status_code")
    if phase=="FINISHED":
        result=graph(secret,"/"+safe_id(account)+"/media_publish",body={"creation_id":safe_id(container)})
        return {"id":safe_id(result.get("id")),"stage":"submitted"}
    if phase in ("ERROR","EXPIRED"):
        return {"id":container,"stage":"rejected"}
    if phase=="IN_PROGRESS":
        return {"id":container,"stage":"container"}
    raise DeliveryError("Container status could not be reconciled")


def verify(platform, account, secret, reference, caption):
    ident=safe_id(reference)
    if platform=="buffer":
        result=buffer_post(secret,ident,"id status channelId text")
        if result.get("id")!=ident or result.get("channelId")!=account or result.get("text")!=caption:
            raise DeliveryError("Publication identity could not be confirmed")
        status=str(result.get("status","")).lower()
        if status in {"sent","published"}:
            return "published"
        if status in {"scheduled","sending"}:
            return "submitted"
        if status in {"error","failed"}:
            return "failed"
        raise DeliveryError("Publication status could not be confirmed")
    params={"fields":"id,is_published,from{id},message"} if platform=="facebook" else {"fields":"id,timestamp,owner,caption"}
    body=graph(secret,"/"+ident,params)
    owner=body.get("from" if platform=="facebook" else "owner") or {}
    if str(body.get("id"))!=ident or str(owner.get("id"))!=account or body.get("message" if platform=="facebook" else "caption")!=caption:
        raise DeliveryError("Publication identity could not be confirmed")
    if platform=="facebook":
        return "published" if body.get("is_published") is True else "submitted"
    return "published" if body.get("timestamp") else "submitted"


def analytics(platform, account, secret, post=None):
    if platform=="buffer":
        if not post:
            return {}
        response=gql(secret,"query { post(input:{id:"+json.dumps(safe_id(post))+
                     "}){id channelId metrics{type value unit} metricsUpdatedAt} }").get("post") or {}
        if response.get("id")!=post or response.get("channelId")!=account or not response.get("metricsUpdatedAt"):
            return {}
        known={"reactions":"reactions","impressions":"impressions","views":"views","comments":"comments","shares":"shares"}
        result={"_provider_timestamp":instant(response["metricsUpdatedAt"])}
        for metric in response.get("metrics") or []:
            value=metric.get("value")
            if (metric.get("unit")=="count" and metric.get("type") in known and type(value) in (int,float)
                    and 0<value<=10**15 and int(value)==value):
                result[known[metric["type"]]]=int(value)
        return result
    target=safe_id(post or account)
    if post:
        fields="like_count,comments_count" if platform=="instagram" else "reactions.limit(0).summary(true),comments.limit(0).summary(true),shares"
    else:
        fields="followers_count" if platform=="instagram" else "followers_count,fan_count"
    row=graph(secret,"/"+target,{"fields":fields})
    values={}
    for name in ("like_count","comments_count","followers_count","fan_count","reactions","comments","shares"):
        value=row.get(name)
        if isinstance(value,dict):
            value=value.get("count") if name=="shares" else (value.get("summary") or {}).get("total_count")
        if type(value) is int and value>=0:
            values[name]=value
    return values



def comments(platform, post, secret):
    if platform not in ("facebook","instagram"):
        raise DeliveryError("Comment reading is unavailable on this integration")
    response=graph(secret,"/"+safe_id(post)+"/comments",{"fields":"id,message,text,created_time,timestamp","limit":10})
    return response.get("data") or []


def instagram_discovery(account, username, secret):
    if not re.fullmatch(r"[a-z0-9._]{1,30}", username):
        raise DeliveryError("Invalid Instagram username")
    fields = "id,media_type,caption,timestamp,permalink,media_url"
    response = graph(secret, "/" + safe_id(account), {
        "fields":f"business_discovery.username({username}){{username,media.limit(10)"
                 f"{{{fields},children.limit(10){{id,media_type,media_url}}}}}}",
    })
    record = response.get("business_discovery")
    if not isinstance(record,dict) or record.get("username") != username:
        raise DeliveryError("Instagram account identity does not match the verified mapping")
    items = record.get("media",{}).get("data",[])
    if not isinstance(items,list):
        raise DeliveryError("Instagram media is unavailable")
    return items[:10]
