#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include "esp_log.h"
#include "nvs_flash.h"      // For NVS functions like nvs_flash_init
#include "esp_err.h"        // For error handling
#include "build_config.h"   // Per-build EID/name/power/interval - see that file
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define TAG "ESP_FMDN"

#if defined(CONFIG_IDF_TARGET_ESP32C3)
#include "esp_nimble_hci.h"
#include "nimble/nimble_port.h"
#include "nimble/nimble_port_freertos.h"
#include "host/ble_hs.h"
#include "host/util/util.h"
#include "services/gap/ble_svc_gap.h"

#elif defined(CONFIG_IDF_TARGET_ESP32)
#include "esp_bt.h"
#include "esp_bt_main.h"   // For esp_bluedroid_* functions
#include "esp_gap_ble_api.h"

#else
#error "Unsupported target"
#endif

// Find My Device Network (FMDN) advertisement
// Octet 	Value 	        Description
// 0 	    0x02 	        Length
// 1 	    0x01 	        Flags data type value
// 2 	    0x06 	        Flags data
// 3 	    0x18 or 0x19 	Length
// 4 	    0x16 	        Service data data type value
// 5 	    0xAA 	        16-bit service UUID
// 6 	    0xFE 	        16-bit service UUID
// 7 	    0x40 or 0x41 	FMDN frame type with unwanted tracking protection mode indication
// 8..27 	Random          20-byte ephemeral identifier
// 28 		Hashed flags

uint8_t adv_raw_data[31] = {
    0x02,   // Length
    0x01,   // Flags data type value
    0x06,   // Flags data
    0x19,   // Length
    0x16,   // Service data data type value
    0xAA,   // 16-bit service UUID
    0xFE,   // 16-bit service UUID
    GFMT_ADV_FRAME_TYPE,   // FMDN frame type with unwanted tracking protection mode indication
            // 20-byte ephemeral identifier (inserted below)
            // Hashed flags (implicitly initialized to 0)
};


// FMDN hashed flags (byte 28 above): battery level in spec bits 5-6,
// unwanted tracking mode in spec bit 7 (the spec numbers bits from the most
// significant one), XORed with GFMT_FLAGS_XOR_MASK - a byte derived from the
// tracker's key at registration, so only its owner can read them. Builds
// without a mask leave the byte at 0, as before.
#ifdef GFMT_FLAGS_XOR_MASK
#define BATTERY_LEVEL_UNSUPPORTED 0
#define BATTERY_LEVEL_NORMAL 1
#define BATTERY_LEVEL_LOW 2
#define BATTERY_LEVEL_CRITICAL 3

// Returns one of the BATTERY_LEVEL_* values above. Fixed to the build
// setting for now - replace with an ADC reading of the battery voltage on
// boards wired for it.
static uint8_t read_battery_level(void)
{
    return GFMT_BATTERY_LEVEL;
}

static uint8_t hashed_flags(void)
{
    uint8_t flags = (uint8_t)((read_battery_level() & 0x03) << 1);
    if (GFMT_ADV_FRAME_TYPE == 0x41) {
        flags |= 0x01;  // unwanted tracking mode
    }
    return flags ^ GFMT_FLAGS_XOR_MASK;
}
#endif

// Function to convert a hex string into a byte array
void hex_string_to_bytes(const char *hex, uint8_t *bytes, size_t len) {
    for (size_t i = 0; i < len; i++) {
        sscanf(hex + 2 * i, "%2hhx", &bytes[i]);
    }
}

#ifdef GFMT_APPLE_ADV_KEY
// Apple Find My (OpenHaystack format): the 28-byte advertisement key is split
// between the random static address (first 6 bytes, top two bits set) and
// the manufacturer data below. Advertised in turns with the FMDN frame, each
// for GFMT_NETWORK_SWITCH_MS.
#ifndef GFMT_NETWORK_SWITCH_MS
#define GFMT_NETWORK_SWITCH_MS 2000
#endif

static uint8_t apple_adv_data[31];
static uint8_t apple_addr[6];   // most significant byte first

static void build_apple_adv(void)
{
    uint8_t key[28];
    hex_string_to_bytes(GFMT_APPLE_ADV_KEY, key, 28);

    apple_addr[0] = key[0] | 0xC0;
    memcpy(&apple_addr[1], &key[1], 5);

    apple_adv_data[0] = 0x1e;   // Length
    apple_adv_data[1] = 0xff;   // Manufacturer specific data
    apple_adv_data[2] = 0x4c;   // Apple company id
    apple_adv_data[3] = 0x00;
    apple_adv_data[4] = 0x12;   // Offline finding
    apple_adv_data[5] = 0x19;   // Offline finding data length
    apple_adv_data[6] = 0x00;   // Status
    memcpy(&apple_adv_data[7], &key[6], 22);
    apple_adv_data[29] = key[0] >> 6;
    apple_adv_data[30] = 0x00;  // Hint
}
#endif

#if defined(CONFIG_IDF_TARGET_ESP32C3)
// BLE advertising callback
static int ble_advertise_cb(struct ble_gap_event *event, void *arg)
{
    switch (event->type) {
        case BLE_GAP_EVENT_ADV_COMPLETE:
            ESP_LOGI(TAG, "Advertising completed");
            break;
        default:
            break;
    }
    return 0;
}

static struct ble_gap_adv_params nimble_adv_params = {
    .conn_mode = BLE_GAP_CONN_MODE_NON,
    .disc_mode = BLE_GAP_DISC_MODE_GEN,
    .itvl_min = GFMT_ADV_INTERVAL_UNITS,
    .itvl_max = GFMT_ADV_INTERVAL_UNITS
};

// Set up and start advertising
static void ble_start_advertising(uint8_t *adv_raw_data, size_t adv_raw_data_len)
{
    ble_gap_adv_set_data(adv_raw_data, adv_raw_data_len);

    // Start advertising
    ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, NULL, BLE_HS_FOREVER, &nimble_adv_params, ble_advertise_cb, NULL);

    ESP_LOGI(TAG, "Started advertising");
}

#ifdef GFMT_APPLE_ADV_KEY
static void alternate_networks_task(void *param)
{
    uint8_t addr_le[6];  // NimBLE takes addresses least significant byte first
    for (int i = 0; i < 6; i++) {
        addr_le[i] = apple_addr[5 - i];
    }
    ble_hs_id_set_rnd(addr_le);

    bool apple = true;
    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(GFMT_NETWORK_SWITCH_MS));
        ble_gap_adv_stop();
        if (apple) {
            ble_gap_adv_set_data(apple_adv_data, sizeof(apple_adv_data));
            ble_gap_adv_start(BLE_OWN_ADDR_RANDOM, NULL, BLE_HS_FOREVER, &nimble_adv_params, ble_advertise_cb, NULL);
        } else {
            ble_gap_adv_set_data(adv_raw_data, sizeof(adv_raw_data));
            ble_gap_adv_start(BLE_OWN_ADDR_PUBLIC, NULL, BLE_HS_FOREVER, &nimble_adv_params, ble_advertise_cb, NULL);
        }
        apple = !apple;
    }
}
#endif

static void ble_host_task(void *param)
{
    ESP_LOGI(TAG, "BLE Host Task Started");
    nimble_port_run();
    nimble_port_freertos_deinit();
}

// Sync callback
static void on_sync(void)
{
    // Set device name
    ble_svc_gap_device_name_set(GFMT_DEVICE_NAME);
    
    // Start advertising
    ble_start_advertising(adv_raw_data, sizeof(adv_raw_data));
    //print adv raw data
    ESP_LOGI(TAG, "adv_raw_data: %s", adv_raw_data);
#ifdef GFMT_APPLE_ADV_KEY
    xTaskCreate(alternate_networks_task, "alt_networks", 3072, NULL, 5, NULL);
#endif
}
#endif

void app_main() {
    // Initialize NVS (required for BLE initialization)
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);



    // 20-byte ephemeral identifier
    uint8_t eid_bytes[20];
    hex_string_to_bytes(GFMT_EID_STRING, eid_bytes, 20);
    memcpy(&adv_raw_data[8], eid_bytes, 20);
#ifdef GFMT_FLAGS_XOR_MASK
    adv_raw_data[28] = hashed_flags();
#endif
#ifdef GFMT_APPLE_ADV_KEY
    build_apple_adv();
#endif

    #if defined(CONFIG_IDF_TARGET_ESP32C3)
        ESP_LOGI(TAG, "Initializing BLE");
        
        // Initialize NimBLE - ESP-IDF v5.3 style
        ESP_ERROR_CHECK(nimble_port_init());
        
        // Initialize the NimBLE host configuration
        ble_hs_cfg.sync_cb = on_sync;
        
        // Initialize GAP service
        ble_svc_gap_init();
        
        // Create host task
        nimble_port_freertos_init(ble_host_task);

    #elif defined(CONFIG_IDF_TARGET_ESP32)
        // Initialize Bluetooth controller
        esp_bt_controller_config_t bt_cfg = BT_CONTROLLER_INIT_CONFIG_DEFAULT();
        ESP_ERROR_CHECK(esp_bt_controller_init(&bt_cfg));
        ESP_ERROR_CHECK(esp_bt_controller_enable(ESP_BT_MODE_BLE));

        // Initialize Bluedroid stack
        ESP_ERROR_CHECK(esp_bluedroid_init());
        ESP_ERROR_CHECK(esp_bluedroid_enable());

        // Set BLE device name and TX power
        ESP_ERROR_CHECK(esp_ble_gap_set_device_name(GFMT_DEVICE_NAME));
        ESP_ERROR_CHECK(esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_DEFAULT, GFMT_TX_POWER_LEVEL));
        ESP_ERROR_CHECK(esp_ble_tx_power_set(ESP_BLE_PWR_TYPE_ADV, GFMT_TX_POWER_LEVEL));
        ESP_LOGI(TAG, "Set BLE device name and TX power");


        ESP_ERROR_CHECK(esp_ble_gap_config_adv_data_raw(adv_raw_data, sizeof(adv_raw_data)));

        // Configure advertisement parameters
        esp_ble_adv_params_t adv_params = {

            // change GFMT_ADV_INTERVAL_UNITS in build_config.h if you want to save power
            .adv_int_min = GFMT_ADV_INTERVAL_UNITS,
            .adv_int_max = GFMT_ADV_INTERVAL_UNITS,

            .adv_type = ADV_TYPE_NONCONN_IND,
            .own_addr_type = BLE_ADDR_TYPE_PUBLIC,
            .channel_map = ADV_CHNL_ALL,
            .adv_filter_policy = ADV_FILTER_ALLOW_SCAN_ANY_CON_ANY,
        };

        // Start advertising
        ESP_ERROR_CHECK(esp_ble_gap_start_advertising(&adv_params));
        ESP_LOGI(TAG, "BLE advertising started.");

#ifdef GFMT_APPLE_ADV_KEY
        // Take turns with the Apple advertisement from here on. Bluedroid
        // applies each call asynchronously, so a short pause lets the stop,
        // the new address and the new data land before advertising restarts.
        bool apple = true;
        for (;;) {
            vTaskDelay(pdMS_TO_TICKS(GFMT_NETWORK_SWITCH_MS));
            esp_ble_gap_stop_advertising();
            vTaskDelay(pdMS_TO_TICKS(20));
            if (apple) {
                esp_ble_gap_set_rand_addr(apple_addr);
                esp_ble_gap_config_adv_data_raw(apple_adv_data, sizeof(apple_adv_data));
                adv_params.own_addr_type = BLE_ADDR_TYPE_RANDOM;
            } else {
                esp_ble_gap_config_adv_data_raw(adv_raw_data, sizeof(adv_raw_data));
                adv_params.own_addr_type = BLE_ADDR_TYPE_PUBLIC;
            }
            vTaskDelay(pdMS_TO_TICKS(20));
            esp_ble_gap_start_advertising(&adv_params);
            apple = !apple;
        }
#endif
    #endif
}