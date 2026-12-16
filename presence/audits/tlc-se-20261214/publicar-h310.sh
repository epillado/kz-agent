#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${1:?Indique preparar o publicar}"
mode="$1"
case "$mode" in preparar|publicar) ;; *) exit 2 ;; esac
directory=/home/lalo/kz/presence/audits/tlc-se-20261214
session_tmp=$(mktemp -d /tmp/cyrus-tlc-se-h310.XXXXXXXX)
trap 'chmod 600 "$session_tmp/askpass" 2>/dev/null || true; unlink "$session_tmp/askpass" 2>/dev/null || true; unlink "$session_tmp/gitlab.pem" 2>/dev/null || true; rmdir "$session_tmp" 2>/dev/null || true' EXIT
host=10.100.13.234
expected_fingerprint=85:B6:5F:FF:79:FF:69:0A:E0:CC:BD:34:82:41:97:7C:11:BE:2E:43:4C:DD:E2:9F:97:8B:7E:9E:61:F1:4E:C8
timeout 8 openssl s_client -connect "$host:443" </dev/null 2>/dev/null |
  openssl x509 -out "$session_tmp/gitlab.pem"
actual_fingerprint=$(openssl x509 -in "$session_tmp/gitlab.pem" -noout -fingerprint -sha256 | cut -d= -f2)
test "$actual_fingerprint" = "$expected_fingerprint"
pin=$(openssl x509 -in "$session_tmp/gitlab.pem" -pubkey -noout |
  openssl pkey -pubin -outform DER | openssl dgst -sha256 -binary | openssl base64 -A)
auth_file=/home/lalo/.config/nemo/gitlab-se.env
test "$(stat -c '%a %u' "$auth_file")" = "600 $(id -u)"
set -a
source "$auth_file"
set +a
test -n "$GITLAB_SE_USER" && test -n "$GITLAB_SE_PASS"
cat >"$session_tmp/askpass" <<'ASKPASS'
#!/bin/sh
case "$1" in
  *Username*) printf '%s\n' "$GITLAB_SE_USER" ;;
  *Password*) printf '%s\n' "$GITLAB_SE_PASS" ;;
  *) exit 1 ;;
esac
ASKPASS
chmod 700 "$session_tmp/askpass"
export GIT_ASKPASS="$session_tmp/askpass" GIT_TERMINAL_PROMPT=0
export LC_ALL=C
branch=refs/heads/delivery/staging
components=(backend frontend)
repos=(
  /home/lalo/Workspace/tlc-g2-backend-core-backend
  /home/lalo/Workspace/tlc-g2-frontend-web-frontend
)
bases=(702137ee67a79c963dbecb96d471e3e84aee0c9e f7035f61826fc96f615b4774b72ddea77d8af6f3)
sources=(70e00147c5a0c7d72fc45d7534dc5aea1e798277 6b0ece1cbcb42f6efec13382499c6cbfdd391816)
trees=(aeb34306ccd9c1c89fb7d63f4687445e8050d396 64f25f8461e3fb7e8920bb8fc5ddcd4b595dfb92)
declare -a releases
git_se() {
  git -c http.sslVerify=false -c "http.pinnedPubkey=sha256//$pin" -c credential.helper= "$@"
}
punta() {
  local url="$1"
  git_se ls-remote --exit-code "$url" "$branch" | awk -v branch="$branch" '$2 == branch {print $1}'
}

if [[ "$mode" = preparar ]]; then
  for i in "${!components[@]}"; do
    repo="${repos[i]}"
    git -C "$repo" fetch --no-tags origin refs/heads/staging:refs/cyrus/tlc-se-preflight/staging
    test "$(git -C "$repo" rev-parse refs/cyrus/tlc-se-preflight/staging)" = "${sources[i]}"
  done
  python3 "$directory/preparar-arboles.py" >"$directory/arboles-h310.log"
fi

for i in "${!components[@]}"; do
  component="${components[i]}"
  repo="${repos[i]}"
  base="${bases[i]}"
  tree="${trees[i]}"
  url="https://$host/tlcg2/$component.git"
  candidate_ref="refs/cyrus/tlc-se-release/20261214/$component"
  actual=$(punta "$url")

  if [[ "$mode" = preparar ]]; then
    test "$actual" = "$base"
    git_se -C "$repo" fetch --no-tags "$url" "$branch:refs/cyrus/tlc-se-preflight/se-delivery"
    test "$(git -C "$repo" rev-parse refs/cyrus/tlc-se-preflight/se-delivery)" = "$base"
    test "$(git -C "$repo" cat-file -t "$tree")" = tree
    git -C "$repo" diff --check "${sources[i]}" "$tree"
    git -C "$repo" diff --stat "$base" "$tree" >"$directory/$component-diff-entrega.log"
    institutional_name=$(git -C "$repo" show -s --format=%an "$base")
    institutional_email=$(git -C "$repo" show -s --format=%ae "$base")
    test "$(git -C "$repo" config user.name)" = "$institutional_name"
    case "$institutional_email" in *@cognitio.lat) ;; *) exit 1 ;; esac
    release=$(printf '%s\n' 'Entrega ODT 01 TLC G2 - actualización de seguridad 2026-12-14' |
      git -C "$repo" -c "user.name=$institutional_name" -c "user.email=$institutional_email" \
        -c commit.gpgsign=false commit-tree "$tree" -p "$base")
    test "$(git -C "$repo" show -s --format=%ae "$release")" = "$institutional_email"
    test "$(git -C "$repo" show -s --format=%ce "$release")" = "$institutional_email"
    git -C "$repo" update-ref "$candidate_ref" "$release"
  else
    release=$(git -C "$repo" rev-parse "$candidate_ref")
    test "$actual" = "$base" || test "$actual" = "$release"
  fi

  test "$(git -C "$repo" rev-parse "$release^")" = "$base"
  test "$(git -C "$repo" rev-parse "$release^{tree}")" = "$tree"
  test "$(git -C "$repo" rev-list --count "$base..$release")" = 1
  test "$(git -C "$repo" log -1 --format=%B "$release" | git interpret-trailers --parse)" = ''
  releases[i]="$release"
  printf '%s base=%s candidato=%s árbol=%s punta=%s\n' "$component" "$base" "$release" "$tree" "$actual"

  if [[ "$actual" != "$release" ]]; then
    git_se -C "$repo" push --dry-run --porcelain "$url" "$release:$branch"
  fi
done

if [[ "$mode" = publicar ]]; then
  for i in "${!components[@]}"; do
    component="${components[i]}"
    repo="${repos[i]}"
    url="https://$host/tlcg2/$component.git"
    release="${releases[i]}"
    actual=$(punta "$url")
    if [[ "$actual" != "$release" ]]; then
      test "$actual" = "${bases[i]}"
      git_se -C "$repo" push --porcelain "$url" "$release:$branch"
    fi
    test "$(punta "$url")" = "$release"
    printf '%s %s %s remoto verificado\n' "$component" "$branch" "$release"
  done
fi
