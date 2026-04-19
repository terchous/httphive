Yes, both can integrate well. Here's how each fits:

---

## Burp Suite Integration

**Best approach: Burp as a proxy → your backend as a logger**

### Option 1 — Custom Burp Extension (Jython/Java)
Write a Burp extension that intercepts traffic and POSTs entries to your FastAPI backend automatically.

```python
# burp_extension.py (runs inside Burp via Jython)
from burp import IBurpExtender, IHttpListener
import urllib2, json

class BurpExtender(IBurpExtender, IHttpListener):
    def registerExtenderCallbacks(self, callbacks):
        self._callbacks = callbacks
        callbacks.registerHttpListener(self)

    def processHttpMessage(self, toolFlag, messageIsRequest, messageInfo):
        if not messageIsRequest:
            request = self._callbacks.analyzeRequest(messageInfo)
            response = self._callbacks.analyzeResponse(messageInfo.getResponse())

            entry = {
                "url": str(request.getUrl()),
                "method": request.getMethod(),
                "headers": {str(h): str(h) for h in request.getHeaders()},
                "status_code": response.getStatusCode(),
                "source": "burp"
            }
            # POST to your FastAPI backend
            req = urllib2.Request("http://localhost:8000/entries", 
                                  json.dumps(entry), 
                                  {"Content-Type": "application/json"})
            urllib2.urlopen(req)
```

### Option 2 — Burp Collaborator Polling
Use Burp's built-in collaborator and poll its API, then forward findings to your backend. Good for out-of-band detection workflows.

### Option 3 — Export + Import (simpler)
Burp can export to **HAR format** — your backend already handles HAR import in Phase 3 of the build plan. No extension needed.

---

## OWASP ZAP Integration

ZAP has a **built-in REST API** which makes this *much easier* than Burp.

### Option 1 — ZAP REST API Sync (best fit)
Your FastAPI backend can **pull directly from a running ZAP instance**:

```python
# backend/integrations/zap.py
import httpx

ZAP_BASE = "http://localhost:8080"
ZAP_API_KEY = "your-zap-key"

async def pull_zap_history(collection_id: str):
    async with httpx.AsyncClient() as client:
        # Get all URLs ZAP has seen
        r = await client.get(f"{ZAP_BASE}/JSON/core/view/urls/",
                             params={"apikey": ZAP_API_KEY})
        urls = r.json()["urls"]

        for url in urls:
            # Get full message details
            msgs = await client.get(f"{ZAP_BASE}/JSON/core/view/messages/",
                                    params={"apikey": ZAP_API_KEY, "baseurl": url})
            for msg in msgs.json()["messages"]:
                await save_entry_from_zap(msg, collection_id)

async def pull_zap_alerts(collection_id: str):
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{ZAP_BASE}/JSON/alert/view/alerts/",
                             params={"apikey": ZAP_API_KEY})
        return r.json()["alerts"]  # Risk, description, evidence, etc.
```

### Option 2 — ZAP as Proxy for your CLI
Configure your CLI's `httpx` client to route through ZAP, so every replay is automatically scanned:

```python
# cli/commands/fetch.py
import httpx

def replay_entry(entry, through_zap=False):
    proxies = {"http://": "http://localhost:8080",
               "https://": "http://localhost:8080"} if through_zap else None
    
    with httpx.Client(proxies=proxies, verify=False) as client:
        response = client.request(
            method=entry.method,
            url=entry.url,
            headers=entry.headers,
            params=entry.query_params
        )
    return response
```

```bash
# CLI usage
httphive fetch abc123 --replay --via-zap
```

---

## How They Fit the Architecture

```
┌─────────────┐     HAR/extension      ┌─────────────────┐
│  Burp Suite │ ─────────────────────► │                 │
└─────────────┘                        │  Your FastAPI   │
                                       │    Backend      │
┌─────────────┐     REST API sync      │                 │
│  OWASP ZAP  │ ◄────────────────────► │  /integrations  │
│  (REST API) │     proxy replay       │    /zap         │
└─────────────┘                        │    /burp        │
                                       └─────────────────┘
                                                │
                                    ┌───────────┴──────────┐
                                    │  CLI / Web UI        │
                                    │  (view alerts,       │
                                    │   tag findings,      │
                                    │   share with team)   │
                                    └──────────────────────┘
```

---

## Extended Data Model for Security Findings

Add these fields to your `Entry` model to handle security tool output:

```python
class Entry(Base):
    # ... existing fields ...
    
    # Security metadata
    source        = Column(String)   # "burp", "zap", "manual"
    risk_level    = Column(String)   # "high", "medium", "low", "info"
    alert_type    = Column(String)   # "SQLi", "XSS", "IDOR", etc.
    evidence      = Column(Text)     # raw snippet from the tool
    cwe_id        = Column(Integer)  # e.g. CWE-89
    zap_alert_id  = Column(String)   # dedup against ZAP's own IDs
    is_false_pos  = Column(Boolean)  # team can mark false positives
```

---

## Recommended Approach by Use Case

| Goal | Best Integration |
|---|---|
| Passive logging of all traffic | Burp extension → POST to backend |
| Active scanning results | ZAP REST API pull |
| Replay entries through a scanner | CLI `--via-zap` proxy flag |
| Quick one-off import | HAR export → your `/import/har` endpoint |
| CI/CD pipeline scanning | ZAP Docker + REST API in your backend |

ZAP is the easier starting point since its REST API is open and well-documented. Burp's extension approach gives you more control but requires Burp Pro for the full API surface. Want me to scaffold the ZAP integration module or the Burp extension in more detail?
