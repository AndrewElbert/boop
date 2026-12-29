# env.sh - "source" this, and idf.py and the compiler work in that shell. Changes nothing outside of it.
export IDF_TOOLS_PATH="$HOME/homelab/tools/robot/espressif" IDF_COMPONENT_CACHE_PATH="$HOME/homelab/tools/robot/espressif/component_cache" IDF_CCACHE_ENABLE=0
export PATH="/usr/local/opt/python@3.12/libexec/bin:$PATH"
. "$HOME/homelab/tools/robot/esp-idf/export.sh" > /dev/null
