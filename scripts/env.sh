# Shared by CLI, Git hooks and Obsidian (which often inherits only /usr/bin).
if [[ "$(uname -s)" == Darwin ]]; then
  export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
fi
blog_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
pin=$(cat "$blog_root/.hugo-version")
if [[ -x "$blog_root/resources/hugo-$pin/hugo" ]]; then
  export PATH="$blog_root/resources/hugo-$pin:$PATH"
fi
if [[ -x "$blog_root/.venv/bin/python3" ]]; then
  export PATH="$blog_root/.venv/bin:$PATH"
fi
export HUGO_CACHEDIR="${HUGO_CACHEDIR:-$blog_root/resources/hugo-cache}"
