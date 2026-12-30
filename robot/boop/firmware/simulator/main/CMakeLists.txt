# Four programs for the simulated chip: "tape" compares pictures (main.cpp), "alive" lets everybody talk at once (alive.cpp), in "talk" he speaks (talk.cpp), and "ear" is his real ear (ear.cpp)
set(program "$ENV{BOOP_PROGRAM}")
if(program STREQUAL "alive")
    idf_component_register(SRCS alive.cpp "${CMAKE_CURRENT_LIST_DIR}/../../robot/quick_keys.cc" REQUIRES boop espressif__cjson esp_psram nvs_flash esp_eth esp_netif esp_event esp_timer mbedtls)
elseif(program STREQUAL "talk")                                 # M5Stack's sound service as it is on Boop, out of the copy that ../build.sh makes, with the same switches
    set(S "$ENV{BOOP_SRC}")
    set(M "${S}/xiaozhi-esp32/main")
    set(SR "${S}/managed_components/espressif__esp-sr")
    idf_component_register(SRCS talk.cpp "${S}/main/hal/boop/breath.cc" "${M}/audio/audio_service.cc" "${M}/audio/audio_codec.cc" "${M}/audio/engines/afe_audio_engine.cc"
            "${M}/audio/wake_words/wake_word_audio_cache.cc" "${M}/audio/demuxer/ogg_demuxer.cc"
        INCLUDE_DIRS ../talk "${S}/main" "${M}" "${M}/audio" "${M}/audio/demuxer" "${M}/protocols" "${SR}/include/esp32s3" "${SR}/src/include"
        REQUIRES espressif__cjson espressif__esp_audio_codec espressif__esp_audio_effects espressif__gmf_fft esp_psram esp_timer esp_driver_i2s esp_partition nvs_flash lwip)
    file(STRINGS "$ENV{BOOP_SETTINGS}" switches REGEX "^CONFIG_(USE|SEND|STACKCHAN)_[A-Z_]+=y")
    list(TRANSFORM switches REPLACE "=y.*" "=1")
    target_compile_definitions(${COMPONENT_LIB} PRIVATE ${switches})
    target_compile_options(${COMPONENT_LIB} PRIVATE -Wno-missing-field-initializers)                                # M5Stack's files are not ours to tidy up
    target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=_ZN10boop_robot10breathlessEv")                     # so the test can send the guard away
elseif(program STREQUAL "ear")                                  # Espressif's real library, and around it the same files as on Boop
    set(R "${CMAKE_CURRENT_LIST_DIR}/../../robot")
    idf_component_register(SRCS ear.cpp "${R}/own_voice.cc" INCLUDE_DIRS "${R}" REQUIRES espressif__esp-sr espressif__dl_fft esp_psram esp_partition spi_flash heap)
    target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=heap_caps_aligned_calloc" "-Wl,--wrap=dl_fft_table_acquire" "-u __wrap_dl_fft_table_acquire")
else()
    idf_component_register(SRCS main.cpp REQUIRES boop espressif__cjson esp_psram nvs_flash)
endif()
