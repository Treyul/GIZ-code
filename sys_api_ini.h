/*
 * This file contains the initialization of esp settings such as
 *          #wifi configuration
 *          #gps and gsm configuration
 *          #API consumption settings
*/
// declare that these variables is defined elsewhere, will be discovered during compile time
// extern HardwareSerial sim7600;
// extern SIM76XX SIM7600;
extern LiquidCrystal_I2C lcd;

#include <WiFi.h>

// when GSM is not to be used
void wifi_setup()
{
  WiFi.mode(WIFI_STA);
    WiFi.begin("BSN", "Bradley@123");
    
    // if ( WiFi.status() )
    //  switch (WiFi.status()) {
    //   case WL_NO_SSID_AVAIL: Serial.println("[WiFi] SSID not found"); break;
    //   case WL_CONNECT_FAILED:
    //     Serial.print("[WiFi] Failed - WiFi not connected! Reason: ");
    //     return;
    //     break;
    //   case WL_CONNECTION_LOST: Serial.println("[WiFi] Connection was lost"); break;
    //   case WL_SCAN_COMPLETED:  Serial.println("[WiFi] Scan is completed"); break;
    //   case WL_DISCONNECTED:    Serial.println("[WiFi] WiFi is disconnected"); break;
    //   case WL_CONNECTED:
    //     Serial.println("[WiFi] WiFi is connected!");
    //     Serial.print("[WiFi] IP address: ");
    //     Serial.println(WiFi.localIP());
    //     return;
    //     break;
    //   default:
    //     Serial.print("[WiFi] WiFi Status: ");
    //     Serial.println(WiFi.status());
    //     break;
    // }
    int skip = 0;
     while (WiFi.status() != WL_CONNECTED && skip < 20) {
    delay(500);
    Serial.print(".");
    skip++;
  }

  Serial.println("");
  Serial.println("WiFi connected!");
  Serial.println("IP address: ");
  Serial.println(WiFi.localIP());
}


// create task to run this separately as module takes 25s to start up
void sim_setup()
{
  // start UART connnection 
  sim7600.begin(115200, SERIAL_8N1, RXD2, TXD2);

  Serial.println("Initializing SIM7600... repeat");
  lcd.clear();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("SIM7600 starting");
  lcd.setCursor(1,1);
  lcd.print("up");
  
  sim7600.println("AT");
}

// setup sim7600 connection using AIS library
// void SIM7600_SETUP()
// {
//   // TODO attempt connection 3-5 times before declaring failure to connect
//   int connection_try = 0;
//   if (!SIM7600.begin() )
//   {
//     Serial.println("Attempting to connect to GSM");
//     // connection_try++;
//   }
//   Serial.println("Success()ully connected to SIM services");
// }