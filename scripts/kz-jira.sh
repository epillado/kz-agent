#!/usr/bin/env bash
# ==============================================================================
# kz-jira.sh — Efector de Jira Cloud (Scoped API Token) para Kz y hermanas
# ==============================================================================
set -euo pipefail

# Buscar jira.env según identidad o fallback en ~/.config/{kz,pau,kora,samy}/jira.env
JIRA_ENV=""
for cand in \
  "${JIRA_ENV_FILE:-}" \
  "${HOME}/.config/kz/jira.env" \
  "${HOME}/.config/pau/jira.env" \
  "${HOME}/.config/kora/jira.env" \
  "${HOME}/.config/samy/jira.env"; do
  if [[ -n "$cand" && -f "$cand" ]]; then
    JIRA_ENV="$cand"
    break
  fi
done

if [[ -n "$JIRA_ENV" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "$JIRA_ENV"
  set +a
fi

: "${JIRA_EMAIL:?Falta JIRA_EMAIL en jira.env}"
: "${JIRA_API_TOKEN:?Falta JIRA_API_TOKEN en jira.env}"
: "${JIRA_CLOUD_ID:?Falta JIRA_CLOUD_ID en jira.env}"

API_BASE="https://api.atlassian.com/ex/jira/${JIRA_CLOUD_ID}/rest/api/3"
ACTION="${1:-}"
shift || true

usage() {
  cat <<EOF
Uso: $0 <info|search|comment|transitions|transition|myself> [args...]
  info <ISSUE_KEY>                   Muestra resumen, estado, asignado, descripción y comentarios
  search "<JQL>" [limit=20]          Busca issues con JQL
  comment <ISSUE_KEY> "<texto>"      Agrega comentario (ADF) al issue
  transitions <ISSUE_KEY>            Lista transiciones disponibles
  transition <ISSUE_KEY> <id|nombre> Ejecuta transición por ID o nombre
  myself                             Verifica identidad autenticada
EOF
  exit 1
}

[[ -z "$ACTION" ]] && usage

exec python3 - "$API_BASE" "$JIRA_EMAIL" "$JIRA_API_TOKEN" "$ACTION" "$@" <<'PY'
import sys, json, base64, urllib.request, urllib.parse, urllib.error

api_base, email, token, action = sys.argv[1:5]
args = sys.argv[5:]
auth = base64.b64encode(f"{email}:{token}".encode()).decode()

def req(method, path, body=None):
    url = f"{api_base}{path}"
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Basic {auth}", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        sys.stderr.write(f"HTTP {e.code}: {e.read().decode()}\n")
        sys.exit(1)

def adf_text(node):
    if not node or not isinstance(node, dict):
        return ""
    if node.get("type") == "text":
        return node.get("text", "")
    parts = [adf_text(c) for c in node.get("content", [])]
    sep = "\n" if node.get("type") in ("paragraph", "heading", "bulletList", "orderedList", "listItem") else ""
    return sep.join(p for p in parts if p)

if action == "myself":
    _, d = req("GET", "/myself")
    print(f"{d.get('displayName')} <{d.get('emailAddress')}> (accountId={d.get('accountId')})")

elif action == "info":
    if not args:
        sys.exit("Uso: info <ISSUE_KEY>")
    key = args[0]
    _, d = req("GET", f"/issue/{urllib.parse.quote(key)}")
    f = d.get("fields", {})
    print(f"Key:      {d.get('key')}")
    print(f"Tipo:     {(f.get('issuetype') or {}).get('name')}")
    print(f"Estado:   {(f.get('status') or {}).get('name')}")
    print(f"Prior.:   {(f.get('priority') or {}).get('name')}")
    print(f"Asignado: {(f.get('assignee') or {}).get('displayName', 'Sin asignar')}")
    print(f"Reporter: {(f.get('reporter') or {}).get('displayName', '')}")
    print(f"Título:   {f.get('summary')}")
    desc = adf_text(f.get("description"))
    print(f"Desc.:    {desc or '(vacía)'}")
    comments = (f.get("comment") or {}).get("comments", [])
    if comments:
        print(f"Comentarios ({len(comments)}):")
        for c in comments[-5:]:
            who = (c.get("author") or {}).get("displayName", "?")
            when = (c.get("created") or "")[:16]
            print(f"  - [{when}] {who}: {adf_text(c.get('body'))}")

elif action == "search":
    if not args:
        sys.exit('Uso: search "<JQL>" [limit]')
    jql = args[0]
    limit = int(args[1]) if len(args) > 1 else 20
    _, d = req("POST", "/search/jql", {
        "jql": jql,
        "maxResults": limit,
        "fields": ["summary", "status", "priority", "assignee", "issuetype"]
    })
    issues = d.get("issues", [])
    print(f"Total mostrados: {len(issues)}")
    for it in issues:
        f = it.get("fields", {})
        st = (f.get("status") or {}).get("name", "?")
        pr = (f.get("priority") or {}).get("name", "?")
        asg = (f.get("assignee") or {}).get("displayName", "-")
        print(f"{it['key']}\t[{st}]\t({pr})\t{asg}\t{f.get('summary')}")

elif action == "comment":
    if len(args) < 2:
        sys.exit('Uso: comment <ISSUE_KEY> "<texto>"')
    key, text = args[0], " ".join(args[1:])
    body = {
        "body": {
            "type": "doc",
            "version": 1,
            "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]
        }
    }
    _, d = req("POST", f"/issue/{urllib.parse.quote(key)}/comment", body)
    print(f"✅ Comentario agregado en {key} (id={d.get('id')})")

elif action == "transitions":
    if not args:
        sys.exit("Uso: transitions <ISSUE_KEY>")
    key = args[0]
    _, d = req("GET", f"/issue/{urllib.parse.quote(key)}/transitions")
    for t in d.get("transitions", []):
        print(f"{t['id']}\t{t['name']} -> {(t.get('to') or {}).get('name')}")

elif action == "transition":
    if len(args) < 2:
        sys.exit("Uso: transition <ISSUE_KEY> <id|nombre>")
    key, target = args[0], " ".join(args[1:])
    _, d = req("GET", f"/issue/{urllib.parse.quote(key)}/transitions")
    tid = next((t["id"] for t in d.get("transitions", []) if t["id"] == target or t["name"].lower() == target.lower()), None)
    if not tid:
        avail = ", ".join(f"{t['id']}:{t['name']}" for t in d.get("transitions", []))
        sys.exit(f"Transición '{target}' no encontrada. Disponibles: {avail}")
    req("POST", f"/issue/{urllib.parse.quote(key)}/transitions", {"transition": {"id": tid}})
    print(f"✅ {key} movido a '{target}' (id={tid})")

else:
    sys.exit(f"Acción desconocida: {action}")
PY
