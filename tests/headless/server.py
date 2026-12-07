"""Harness server: REAL plugin_api router + REAL findings tool, SYNTHETIC GitHub data (repo acme/shop)."""
import importlib.util, os, sys, tempfile, json, datetime
from pathlib import Path
ROOT = Path(os.environ["PRS_ROOT"])
os.environ["PR_STUDIO_DATA_DIR"] = tempfile.mkdtemp(prefix="prs-findings-")
sys.path.insert(0, str(ROOT / "dashboard"))
import plugin_api as p
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import uvicorn

spec = importlib.util.spec_from_file_location("pr_studio_pkg", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
pkg = importlib.util.module_from_spec(spec); sys.modules["pr_studio_pkg"] = pkg; spec.loader.exec_module(pkg)

now = datetime.datetime.now(datetime.timezone.utc)
def ts(h): return (now - datetime.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
AV = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40'><circle cx='20' cy='20' r='20' fill='%23566'/></svg>"
def sha(c): return (c * 40)[:40]
PRS = {
  412: dict(title="Add coupon codes to checkout", author="maya", branch="feat/coupons", head=sha("a"), add=184, dele=12, files=6, h=3, review=None),
  409: dict(title="Fix login redirect loop after password reset", author="ravi", branch="fix/login-loop", head=sha("b"), add=41, dele=9, files=3, h=7, review="REVIEW_REQUIRED"),
  405: dict(title="Update README badges", author="murali", branch="docs/badges", head=sha("c"), add=6, dele=6, files=1, h=26, review=None),
  401: dict(title="Migrate orders table to UUID primary keys", author="dev-ana", branch="db/uuid-orders", head=sha("d"), add=320, dele=88, files=9, h=50, review="REVIEW_REQUIRED"),
  415: dict(title="Show coupon savings on the receipt", author="maya", branch="feat/receipt-savings", head=sha("f"), add=22, dele=3, files=2, h=12, review=None),
}
# Creation order and comment counts differ from update order so each sort is distinguishable.
CREATED_H = {412: 100, 409: 8, 405: 30, 401: 60, 415: 20}
COMMENTS = {412: 5, 409: 1, 405: 0, 401: 12, 415: 2}
def node(n):
    d = PRS[n]
    return dict(number=n, title=d["title"], isDraft=False, state="OPEN", createdAt=ts(CREATED_H[n]), updatedAt=ts(d["h"]), additions=d["add"], deletions=d["dele"],
        headRefName=d["branch"], headRefOid=d["head"], baseRefName="main", changedFiles=d["files"], reviewDecision=d["review"],
        url=f"https://github.com/acme/shop/pull/{n}", author=dict(login=d["author"], avatarUrl=AV), repository=dict(nameWithOwner="acme/shop"),
        comments=dict(totalCount=COMMENTS[n]), commits=dict(nodes=[dict(commit=dict(statusCheckRollup=dict(state="SUCCESS")))]))
PATCH = "@@ -10,6 +10,14 @@ def apply_coupon(cart, code):\n     cart.total = sum(i.price for i in cart.items)\n+    row = db.execute(f\"SELECT pct FROM coupons WHERE code = '{code}'\").fetchone()\n+    if row:\n+        cart.total = cart.total * (100 - row[0]) / 100\n+    return cart\n \n def checkout(cart):\n     charge(cart.total)\n"
def fake_graphql(query, variables):
    if "review:search" in query:
        return dict(review=dict(nodes=[node(412), node(409), node(401)]), mine=dict(nodes=[node(405)]), involved=dict(nodes=[node(415)]))
    if "pullRequests(first:" in query:
        return dict(repository=dict(pullRequests=dict(nodes=[node(k) for k in PRS])))
    n = variables.get("number")
    if "reviewThreads" in query: return dict(repository=dict(pullRequest=dict(reviewThreads=dict(nodes=[]))))
    d = PRS[n]
    return dict(repository=dict(pullRequest=dict(id="X", number=n, title=d["title"], url=f"https://github.com/acme/shop/pull/{n}", state="OPEN", isDraft=False,
        createdAt=ts(d["h"] + 2), updatedAt=ts(d["h"]), bodyHTML="<p>Synthetic demo PR for screenshots.</p>", body="", additions=d["add"], deletions=d["dele"], changedFiles=d["files"],
        headRefName=d["branch"], baseRefName="main", headRefOid=d["head"], reviewDecision=d["review"], mergeable="MERGEABLE", author=dict(login=d["author"], avatarUrl=AV),
        comments=dict(nodes=[]), reviews=dict(nodes=[]), commits=dict(nodes=[dict(commit=dict(oid=d["head"], abbreviatedOid=d["head"][:7], messageHeadline=d["title"], committedDate=ts(d["h"]), url="", author=dict(name=d["author"], user=dict(login=d["author"], avatarUrl=AV)), statusCheckRollup=dict(state="SUCCESS")))]),
        statusCheckRollup=dict(nodes=[dict(commit=dict(statusCheckRollup=dict(state="SUCCESS", contexts=dict(nodes=[dict(__typename="CheckRun", name="tests", status="COMPLETED", conclusion="SUCCESS", detailsUrl="", startedAt=ts(3), completedAt=ts(3))]))))]))))
def fake_rest(method, path, body=None):
    if "/files" in path: return [dict(filename="shop/coupons.py", status="modified", additions=8, deletions=0, changes=8, patch=PATCH)]
    raise RuntimeError("blocked in harness: " + path)
p.graphql = fake_graphql; p.rest = fake_rest

app = FastAPI()
@app.get("/api/status")
def st(): return {"gh": True, "login": "murali", "error": None}
@app.get("/api/repo-from-cwd")
def rfc(cwd: str = ""): return {"repo": None}
@app.get("/api/repos")
def rp(): return {"repos": ["acme/shop"]}
@app.post("/__agent")  # stands in for the model calling the tool
def agent(body: dict): return json.loads(pkg.submit_findings(body))
app.include_router(p.router, prefix="/api")
app.mount("/", StaticFiles(directory=str(Path(__file__).parent), html=True))
uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8791")), log_level="warning")
