# What other people made

Boop's own code is under the [MIT license](LICENSE). These parts come from others and keep their own license.

| Part | Where it is in here | License |
| --- | --- | --- |
| [LVGL](https://github.com/lvgl/lvgl) 9.5 | compiled into `robot/boop/web/boop.wasm`; `robot/boop/lv_conf.h` is made from its template | [MIT](licenses/LVGL.txt) |
| [cJSON](https://github.com/DaveGamble/cJSON) | compiled into `boop.wasm` | [MIT](licenses/cJSON.txt) |
| C and C++ libraries of [wasi-sdk](https://github.com/WebAssembly/wasi-sdk) | compiled into `boop.wasm` | MIT, and Apache 2.0 with LLVM exceptions |
| [Nunito](https://github.com/googlefonts/nunito) | turned into bitmaps: `robot/boop/fonts/boop_*.c`, and in `boop.wasm` | [SIL Open Font License 1.1](licenses/Nunito-OFL.txt) |
| [Fraunces](https://github.com/undercasetype/Fraunces) | turned into bitmaps: `robot/boop/fonts/verse_*.c`, and in `boop.wasm` | [SIL Open Font License 1.1](licenses/Fraunces-OFL.txt) |
| [Material Symbols](https://github.com/google/material-design-icons) | turned into bitmaps: `robot/boop/fonts/icons_*.c`, and in `boop.wasm` | [Apache 2.0](licenses/MaterialSymbols.txt) |
| [StackChan](https://github.com/m5stack/StackChan) by M5Stack | lines around our changes in `robot/boop/firmware/stackchan.patch` | [MIT](licenses/StackChan.txt) |
| [xiaozhi-esp32](https://github.com/78/xiaozhi-esp32) | the same file | [MIT](licenses/xiaozhi-esp32.txt) |
| [smooth_ui_toolkit](https://github.com/Forairaaaaa/smooth_ui_toolkit) | the same file | [MIT](licenses/smooth_ui_toolkit.txt) |

Texts and data:

- **Morning quotes** (`robot/content/mornings.json`): old books whose copyright has ended, from Project Gutenberg and Wikisource. Each quote names its book. Project Gutenberg is a trademark; it has nothing to do with this project.
- **Dance steps** (`robot/boop/src/steps.h`): the Renegade is by Jalaiah Harmon, Corvette Corvette by Dorien Scott (@yvnggprince). We watched videos of the dances and wrote the steps down in a table of our own. No video and no song is in here: `robot/content/dances.json` only says which song Spotify plays, and from which second on.
- **Stations** (`robot/content/mbta.json`): from the MBTA's open interface. **Restaurants** (`robot/content/spots.json`): facts, each with links to where they were read. Opening hours change.
- **First aid** (`robot/content/guide.json`): short steps in our own words, each with its source. No doctor checked them. **In an emergency call 911 first.**

Fonts, compilers, Python packages and M5Stack's source are downloaded by the scripts, not kept here.
This is a hobby project. M5Stack, XiaoZhi, Espressif, the MBTA, Spotify, TikTok and the people who made up the dances did not make it and do not support it.
