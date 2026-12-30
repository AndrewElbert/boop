# Espressif's library for sound asks for its neighbors under their short names, which only their own package manager knows
idf_component_register(REQUIRES espressif__cjson espressif__dl_fft espressif__esp-dsp)
