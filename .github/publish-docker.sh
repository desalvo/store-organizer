#!/usr/bin/env bash
# The publication job runs only after every check, including the browser restart test.
set -euo pipefail
repo=desalvo/store-organizer
source_commit="${GITHUB_SHA:?missing tested commit}"
previous=sha256:4e6125c95532225c63a3d46182c57ef85acd47b8f26ca715ca5cf67fe66bd9a6
version="$repo:0.1.26"
latest="$repo:latest"
: "${TESTED_ID:?missing tested image ID}"

check_head() {
  local head
  head=$(git ls-remote --exit-code origin refs/heads/main | cut -f1)
  [[ "$head" == "$GITHUB_SHA" ]] || { echo "::error::main has advanced"; exit 1; }
}

# Read back public manifests independently of the publisher's Docker credentials.
manifest() {
  local tag="$1" http digest
  http=$(curl -sS --retry 3 --connect-timeout 10 --max-time 30 --head \
    -o "$RUNNER_TEMP/registry-headers" -w '%{http_code}' \
    -H "Authorization: Bearer $pull_token" \
    -H 'Accept: application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.oci.image.index.v1+json' \
    "https://registry-1.docker.io/v2/$repo/manifests/$tag") || return 1
  if [[ "$http" == 404 && "$tag" == 0.1.26 ]]; then
    echo absent
    return
  fi
  [[ "$http" == 200 ]] || { echo "::error::Registry HTTP $http on $tag" >&2; return 1; }
  digest=$(awk 'tolower($1) == "docker-content-digest:" {print $2}' "$RUNNER_TEMP/registry-headers" | tr -d '\r')
  [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]] || return 1
  echo "$digest"
}

confirm_image() {
  local digest="$1"
  docker pull "$repo@$digest"
  if [[ "$(docker image inspect -f '{{.Id}}' "$repo@$digest")" != "$TESTED_ID" ]]; then
    echo "::error::The registry holds a different image. Refusing to overwrite it."
    exit 1
  fi
}

check_head
(
  cd "$RUNNER_TEMP/tested"
  sha256sum --check store-organizer-0.1.26.tar.gz.sha256
  docker load --input store-organizer-0.1.26.tar.gz
)
test "$(docker image inspect -f '{{.Id}}' "$version")" = "$TESTED_ID"
test "$(docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$version")" = "$source_commit"
test "$(docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.version"}}' "$version")" = 0.1.26
test "$(docker image inspect -f '{{.Os}}/{{.Architecture}}' "$version")" = linux/amd64

pull_token=$(curl -fsS --retry 3 --max-time 30 "https://auth.docker.io/token?service=registry.docker.io&scope=repository:$repo:pull" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
echo "::add-mask::$pull_token"
published=$(manifest 0.1.26)
current=$(manifest latest)
test "$(manifest 0.1.25)" = "$previous"
test "$(manifest 0.1.24)" = "sha256:4b7605f53999bb4be79209f89e7724e5af95099fc6d23202aafc0b7a30e71f70"
test "$(manifest 0.1.22)" = "sha256:7f6db5e996dec8aa1f4ec4360be1bd5ea5ff8f02bd569d01960b31c2ebf93527"
test "$(manifest 0.1.21)" = "sha256:fed81a90565b3f80343a0a5d7428a27bcc5a799ee822e0db0293dd66229c086d"
test "$(manifest 0.1.20)" = "sha256:bdc93f4806be5fc6986b23e93f4ab9234ce46873cbb2bd27301cea3a424c0b64"
test "$(manifest 0.1.19)" = "sha256:9ece0d2f3732429c14800b7e83d53778631029daa623095f4a11fb87a8e35dee"
test "$(manifest 0.1.18)" = "sha256:9a57a30f59d5410f70d935e3d78d785bba6f6f1a6543aa0ed87d8968049c2f6e"
test "$(manifest 0.1.17)" = "sha256:4c108b922747858a75a590945f9ad8d76bcb56274825dcd55a17caf1d4f21367"
test "$(manifest 0.1.16)" = "sha256:49db250bf93685cb36cf4e3115359c44303ee6af8b270e854a288aa1f12a64bd"
test "$(manifest 0.1.15)" = "sha256:d049fd6fad5531401dae236cd9bd774566ecb5ce44bdf702a9d9cfe5d5f971eb"
test "$(manifest 0.1.14)" = "sha256:7e1491f33a9f215ee7502838dfc0c869612828c6b0446a68fd5bfac535e2035c"
test "$(manifest 0.1.13)" = "sha256:3abcad1cb03f3cf4a28f44fec3db0ff7f1ff2bff7357c57a537553dd1dbb269b"
test "$(manifest 0.1.12)" = "sha256:e2528cc507bcd46ba31fb070432a5fbee577373ce0f0ca35768de2844bc93071"
test "$(manifest 0.1.11)" = "sha256:f9b1be67f9d375648381eeda595616092e39515a4f05c9524282325d4e8561b0"
test "$(manifest 0.1.10)" = "sha256:8d7a8f5ba6a6acd5eff475e2e7930a6f9c57a38d816100e011217571db213bdb"
test "$(manifest 0.1.9)" = "sha256:3b6b67de39fce4c5ef721ecf4530e1a03359cd5b0eead0e8baf819cff40cf98f"
test "$(manifest 0.1.8)" = "sha256:535da92ca5b1fd6b70e031c5f3327f4a40432b1382ba32262bfdb94f9ab3ffae"
test "$(manifest 0.1.7)" = "sha256:1e77a02ba6dc22d1e9269f919f4f1fb33107e4ad432d4c860c438bbd5e8aeeef"
test "$(manifest 0.1.6)" = "sha256:2341f405e82bafa5e4bedbef4cf002b0e243ff94aaebd7dda7af87396069c547"
test "$(manifest 0.1.5)" = "sha256:9c0c14e8ecf202e5e52a1a9b43416fc345db569b41d4f8f1d64bbc3073fecbe3"
test "$(manifest 0.1.4)" = "sha256:af873625e6bfb3d13109dfff6eaf4ef39966d3245c511bb8a627951ae5624da3"
test "$(manifest 0.1.3)" = "sha256:c29f7cb69c3295dfb0877eb702ff7322a2aca5d9945d4c5237725372b9c5d3ae"
test "$(manifest 0.1.2)" = "sha256:4a2c0b4591d31060fbb30c8d168589aedae92bdee0e94f7d86efe6fa890db27d"
test "$(manifest 0.1.1)" = "sha256:9705c7784af9ac9ae258317bc0c639e162525280d002a6d57e8a0b6b460e626f"
test "$(manifest 0.1.0)" = "sha256:8e1445a33a8d35cca4b8387099ab7a02735e1b1de94d85a18b17cd49e1033a93"
if [[ "$current" != "$previous" && "$current" != "$published" ]]; then
  echo "::error::The existing latest tag has changed. Check Docker Hub before publishing."
  exit 1
fi
if [[ "$published" == absent ]]; then
  docker push "$version"
  published=$(manifest 0.1.26)
  test "$published" != absent
fi
confirm_image "$published"
check_head
test "$(manifest latest)" = "$current"
if [[ "$current" != "$published" ]]; then
  docker tag "$version" "$latest"
  docker push "$latest"
fi
test "$(manifest latest)" = "$published"
test "$(manifest 0.1.26)" = "$published"
test "$(manifest 0.1.25)" = "$previous"
test "$(manifest 0.1.24)" = "sha256:4b7605f53999bb4be79209f89e7724e5af95099fc6d23202aafc0b7a30e71f70"
test "$(manifest 0.1.22)" = "sha256:7f6db5e996dec8aa1f4ec4360be1bd5ea5ff8f02bd569d01960b31c2ebf93527"
test "$(manifest 0.1.21)" = "sha256:fed81a90565b3f80343a0a5d7428a27bcc5a799ee822e0db0293dd66229c086d"
test "$(manifest 0.1.20)" = "sha256:bdc93f4806be5fc6986b23e93f4ab9234ce46873cbb2bd27301cea3a424c0b64"
test "$(manifest 0.1.19)" = "sha256:9ece0d2f3732429c14800b7e83d53778631029daa623095f4a11fb87a8e35dee"
test "$(manifest 0.1.18)" = "sha256:9a57a30f59d5410f70d935e3d78d785bba6f6f1a6543aa0ed87d8968049c2f6e"
test "$(manifest 0.1.17)" = "sha256:4c108b922747858a75a590945f9ad8d76bcb56274825dcd55a17caf1d4f21367"
test "$(manifest 0.1.16)" = "sha256:49db250bf93685cb36cf4e3115359c44303ee6af8b270e854a288aa1f12a64bd"
test "$(manifest 0.1.15)" = "sha256:d049fd6fad5531401dae236cd9bd774566ecb5ce44bdf702a9d9cfe5d5f971eb"
test "$(manifest 0.1.14)" = "sha256:7e1491f33a9f215ee7502838dfc0c869612828c6b0446a68fd5bfac535e2035c"
test "$(manifest 0.1.13)" = "sha256:3abcad1cb03f3cf4a28f44fec3db0ff7f1ff2bff7357c57a537553dd1dbb269b"
test "$(manifest 0.1.12)" = "sha256:e2528cc507bcd46ba31fb070432a5fbee577373ce0f0ca35768de2844bc93071"
test "$(manifest 0.1.11)" = "sha256:f9b1be67f9d375648381eeda595616092e39515a4f05c9524282325d4e8561b0"
test "$(manifest 0.1.10)" = "sha256:8d7a8f5ba6a6acd5eff475e2e7930a6f9c57a38d816100e011217571db213bdb"
test "$(manifest 0.1.9)" = "sha256:3b6b67de39fce4c5ef721ecf4530e1a03359cd5b0eead0e8baf819cff40cf98f"
test "$(manifest 0.1.8)" = "sha256:535da92ca5b1fd6b70e031c5f3327f4a40432b1382ba32262bfdb94f9ab3ffae"
test "$(manifest 0.1.7)" = "sha256:1e77a02ba6dc22d1e9269f919f4f1fb33107e4ad432d4c860c438bbd5e8aeeef"
test "$(manifest 0.1.6)" = "sha256:2341f405e82bafa5e4bedbef4cf002b0e243ff94aaebd7dda7af87396069c547"
test "$(manifest 0.1.5)" = "sha256:9c0c14e8ecf202e5e52a1a9b43416fc345db569b41d4f8f1d64bbc3073fecbe3"
test "$(manifest 0.1.4)" = "sha256:af873625e6bfb3d13109dfff6eaf4ef39966d3245c511bb8a627951ae5624da3"
test "$(manifest 0.1.3)" = "sha256:c29f7cb69c3295dfb0877eb702ff7322a2aca5d9945d4c5237725372b9c5d3ae"
test "$(manifest 0.1.2)" = "sha256:4a2c0b4591d31060fbb30c8d168589aedae92bdee0e94f7d86efe6fa890db27d"
test "$(manifest 0.1.1)" = "sha256:9705c7784af9ac9ae258317bc0c639e162525280d002a6d57e8a0b6b460e626f"
test "$(manifest 0.1.0)" = "sha256:8e1445a33a8d35cca4b8387099ab7a02735e1b1de94d85a18b17cd49e1033a93"
echo "Verified $version and $latest at $published from $source_commit" | tee -a "$GITHUB_STEP_SUMMARY"
