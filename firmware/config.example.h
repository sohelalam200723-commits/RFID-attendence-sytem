#ifndef ATTENDX_CONFIG_H
#define ATTENDX_CONFIG_H

// Wi-Fi credentials
#define WIFI_SSID        "YOUR_WIFI_SSID"
#define WIFI_PASSWORD    "YOUR_WIFI_PASSWORD"

// Backend API settings (no trailing slash)
#define SERVER_BASE_URL  "https://rfid-attendence-sytem.onrender.com"

// Device credentials (copy device_secret once from RFID Devices page)
#define DEVICE_UID       "YOUR_DEVICE_UID"
#define DEVICE_SECRET    "YOUR_DEVICE_SECRET"
#define ACTIVE_SESSION_ID 1

// Hardware pinout - ESP32 DevKit V1
#define RC522_SS_PIN     5
#define RC522_RST_PIN    27
// SPI default pins on ESP32: SCK=18, MISO=19, MOSI=23

// 16x2 I2C LCD (PCF8574T backpack)
#define LCD_I2C_ADDR     0x27
#define LCD_SDA_PIN      21
#define LCD_SCL_PIN      22

#endif // ATTENDX_CONFIG_H
