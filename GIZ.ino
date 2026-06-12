#include"sensors.h"
#include"sys_api_ini.h"
#include"dataprocessing.h"

#include <esp_task_wdt.h>

void setup() {
  // start ESP serial
  Serial.begin(115200);
  
  // switch load off
  pinMode(Load_Control,OUTPUT);
  digitalWrite(Load_Control,LOW);

  // Set GPIO pins
  // pinMode(Buzzer_Pin,OUTPUT);
  // noTone(Buzzer_Pin);
  // pinMode(METER_STARTING,OUTPUT);
  // pinMode(METER_ON,OUTPUT);
  // pinMode(METER_ERROR,OUTPUT);
  // pinMode(MQTT_ON,OUTPUT);
  // pinMode(MQTT_OFF,OUTPUT);

  // Disable watchdog temporarily to see where it hangs
    esp_task_wdt_deinit();

  pinMode(PUSH_BUTTON,INPUT);
  // pinMode(PUSH_BUTTON,INPUT);

  // set up other sensors
  lcd.init();

  // digitalWrite(METER_STARTING,HIGH);
  Write_dynamic_Lcd(1,1,16,"System starting up");
  
  rtc.begin();
  bme.begin(0x76);

   if (!SPIFFS.begin(true)) {
    Serial.println("   ✗ Failed to mount SPIFFS!");
    return;
  }
  // connect to GSM using AIS 
  SIM7600_SETUP();
  // Set RTC time and date
  Set_RTC_Time();

  // System should not start if parameters cannot be measured
  while(!ads.begin())
  {
    Serial.println("ADC cannot be setup contact support");
    Write_dynamic_Lcd(1,1,16,"ADC cannot be setup contact support");

  // digitalWrite(METER_ERROR,HIGH);
  }
  // digitalWrite(METER_ERROR,LOW);
  // wifi_setup();
  // setup MQTT
  // espClient.setInsecure();
  MQTT_SETUP();

  // TODO replace this with a function to check if an alarm was set up and if not set condition to set load off by default
   #ifdef TIME_SWITCH
    Set_RTC_Alarm(100);
   #else TIME_SWITCH
    Set_RTC_Alarm(10);
   #endif 
  switch_load(false);
  // Write_dynamic_Lcd(1, 1, 16, "System setup complete");
  // check electricity tokens
  // Serial.;
  // digitalWrite(METER_ON,HIGH);
  // digitalWrite(METER_STARTING,LOW);

}

// TODO register keypad pressing as an interupt

void loop() {


  // read sensor data and encode into json
  JsonDocument power_readings;
  power_readings = V_I_sensor_readings(ADC_SAMPLE_RATE);

  // consumed_tokens = consumed_tokens + power_readings["energy"];
  Serial.print("Consumed power is: ");
  Serial.println(consumed_tokens);

  JsonDocument env_readings;
  env_readings = Temp_H_sensor_readings();
  
  // serialize the json into a string
  String power_message, env_message;
  serializeJson(env_readings, env_message);
  serializeJson(power_readings, power_message);
  serializeJson(power_readings, Serial);
  
  



// Time switching LCD setup
  #ifdef TIME_SWITCH

    // datetime structure
    char date[10] = "hh:mm:ss";
    DateTime Current_Time  = rtc.now();
    DateTime off_time = rtc.getAlarm1();
    DateTime alarm_correct (Current_Time.year(), Current_Time.month(), off_time.day(), off_time.hour(), off_time.minute(), off_time.second());

    char off[20] = "YYYY:MM:DD hh:mm:ss";
    alarm_correct.toString(off);
    // Serial.print(off);
    // Serial.print("----------------");
    String LCD_Time;

    char Current[20] = "YYYY:MM:DD hh:mm:ss";
    Current_Time.toString(Current);
    // Serial.println(Current);
    
    // get time remaining
    TimeSpan time_remaining = alarm_correct - Current_Time;
    int32_t seconds = time_remaining.totalseconds();

    if ( seconds > 0)
    {
    // update lcd screen
    int str_len = LCD_Time.length() + 1; // +1 for the null terminator
    char lcd_time[str_len];             // Create the buffer
    sprintf(lcd_time,"%dD %dH %dM %dS",time_remaining.days(), time_remaining.hours(), time_remaining.minutes(), time_remaining.seconds());
    
    Write_static_Lcd(0, 0, " Time remaining:");
    Write_static_Lcd(3, 1, lcd_time);
    delay(500);
    // lcd.clear();
    
    int button_status = digitalRead(PUSH_BUTTON);
    
    if ( button_status  == LOW) 
    {
      switch_load (true);
      Serial.println("Switched load through button");
      power_readings["current"] = 0.0;      
    }
    else if ( button_status  == HIGH ) 
    {
      switch_load (false);
      Serial.println("Load turned on");
    }
    }

    if ( seconds < 0)
    {
      power_readings["current"] = 0.0;  
    }
      // Store data locally
    if ( Store_Local )
    {
    // get sensor readings
    float Temp = env_readings["Temp"];
    float P_Bar = env_readings["Pressure"];
    float Humid = env_readings["Humidity"];
    float Vol_In = power_readings["Voltage"];
    float Current_In = power_readings["current"];

    // store sensor readings

     const void* values1[] = {&ID ,&Temp, &Humid, &P_Bar, &Vol_In, &Current_In};
    db.insert(values1);
      result = db.saveToFile(DB_FILENAME);
  if (result == IMDB_OK) {
    Serial.println("   ✓ Database saved successfully!");
  } else {
    Serial.printf("   ✗ Error saving: %s\n", ESP32IMDB::resultToString(result));
  }
    ID++;
    // Send data through MQTT
   }
  else {

    Serial.println("Publishing message");
    MQTT_PUBLISH_MSG(PW_SENSOR_TOPIC, power_readings);
    MQTT_PUBLISH_MSG(ENV_SENSOR_TOPIC, env_readings);
    // switch_load(true);
    Client.loop();
    // #endif
    }

    

#else
// test by decreasing the token balance by 0.001
Serial.println("Token based system");
  if (Create_alarm_flag)
  {
   rtc.clearAlarm(1);
    token_balance = token_balance - consumed_tokens;

   // reset consumed tokens to 0.0 or next deduction cycle
   consumed_tokens = 0.0;
   Serial.print("Token balance is");
   Serial.print(token_balance,10);
   // update token stored in NVM
   sett_data.putFloat("tk_bal",token_balance);
   Serial.println("Error happens ater");
   Set_RTC_Alarm(10);
   Create_alarm_flag = false;

    char chr_token_balance[20];
    Serial.print("Token is");
    Serial.println(token_balance);
    dtostrf(token_balance, 10,8 , chr_token_balance);

    Serial.print("Token char is");
    Serial.println(chr_token_balance);
    Write_static_Lcd(0, 0, " Token balance:");
    Write_static_Lcd(2, 1, chr_token_balance);

    // switch load off if token balance falls below 0.01

  }
    // Switch load through push button
    int button_status = digitalRead(PUSH_BUTTON);
    if ( button_status  == LOW && token_balance < 0.01 || button_status  == LOW) 
    {
      switch_load (true);
      Serial.println("Switched load through button");
      power_readings["current"] = 0.0;
    }
    else (  button_status  == HIGH  && token_balance > 0.01 )
    {
      switch_load (false);
    }

      // Store data locally
    if ( Store_Local )
    {
    // get sensor readings
    float Temp = env_readings["Temp"];
    float P_Bar = env_readings["Pressure"];
    float Humid = env_readings["Humidity"];
    float Vol_In = power_readings["Voltage"];
    float Current_In = power_readings["current"];

    // store sensor readings

     const void* values1[] = {&ID ,&Temp, &Humid, &P_Bar, &Vol_In, &Current_In};
    db.insert(values1);
      result = db.saveToFile(DB_FILENAME);
  if (result == IMDB_OK) {
    Serial.println("   ✓ Database saved successfully!");
  } else {
    Serial.printf("   ✗ Error saving: %s\n", ESP32IMDB::resultToString(result));
  }
    ID++;
    // Send data through MQTT
   }
  else {

    Serial.println("Publishing message");
    MQTT_PUBLISH_MSG(PW_SENSOR_TOPIC, power_readings);
    MQTT_PUBLISH_MSG(ENV_SENSOR_TOPIC, env_readings);
    // switch_load(true);
    Client.loop();
    // #endif
    }

    


#endif


}
