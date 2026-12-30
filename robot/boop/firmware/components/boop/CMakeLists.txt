# Boop's screen program as a building block for the chip: the same files as in the preview, nothing copied, nothing changed.
# On top of them: device.cpp (many tasks, one screen), line.cpp (the line to the Mac), tune.cpp (numbers that the Mac may change), memory.cpp (LVGL uses
# the big memory), memory.lf (what may not stay in the small one), hot.lf (what has to be in it), quick_math.h (sine and floor the short way).
# After a new file: touch this one, or the build does not see it.
get_filename_component(boop "${CMAKE_CURRENT_LIST_DIR}/../../.." ABSOLUTE)
file(GLOB sources "${boop}/src/*.cpp" "${boop}/fonts/*.c" "${CMAKE_CURRENT_LIST_DIR}/*.cpp")
idf_component_register(SRCS ${sources} INCLUDE_DIRS "." "${boop}/src" "${boop}/fonts" REQUIRES lvgl__lvgl freertos PRIV_REQUIRES espressif__cjson esp_timer esp_netif lwip heap mbedtls LDFRAGMENTS memory.lf hot.lf)
# M5Stack builds everything to be small. This part has to be quick: with -Os a picture takes 25 % longer (-O3 gains 0.7 % more for 37 kB). LVGL, too: 6 % quicker, as much as 8 kB
# of the fast memory would bring, for 85 kB of the flash. The other two: the compiler makes no copies of a function under a name like run$constprop$0, because hot.lf can not name those
idf_component_get_property(lvgl lvgl__lvgl COMPONENT_LIB)
foreach(quick ${COMPONENT_LIB} ${lvgl})
    target_compile_options(${quick} PRIVATE -O2 -fno-ipa-cp -fno-ipa-sra)
endforeach()
target_compile_options(${COMPONENT_LIB} PRIVATE "$<$<COMPILE_LANGUAGE:CXX>:SHELL:-include ${CMAKE_CURRENT_LIST_DIR}/quick_math.h>")       # with it a picture awake takes 6 % less, see there
target_link_libraries(${COMPONENT_LIB} INTERFACE "-u lv_malloc_core")       # LVGL looks for its memory functions here
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_tls_conn_new_sync" "-Wl,--wrap=mbedtls_ssl_set_bio")          # see robot/quick_line.cc
target_compile_definitions(everest PRIVATE MBEDTLS_ECDH_VARIANT_EVEREST_ENABLED)                # a part of Mbed TLS that Espressif builds empty. See robot/quick_keys.cc
target_compile_options(everest PRIVATE -O2)
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=mbedtls_psa_ecp_export_public_key" "-Wl,--wrap=mbedtls_psa_key_agreement_ecdh" "-u __wrap_mbedtls_psa_key_agreement_ecdh" "-Wl,--wrap=mbedtls_mpi_mod_mpi")
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=heap_caps_aligned_calloc" "-Wl,--wrap=dl_fft_table_acquire" "-u __wrap_dl_fft_table_acquire")                   # see robot/own_voice.cc
target_link_libraries(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=esp_codec_dev_vol_calc_reg")     # see robot/volume.cc
