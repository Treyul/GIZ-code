/*
 * this file contains the defination of the GPIO pins used and the sensors
 * connected to each IO pin
 * It also manages the external libraries that are to be included in the 
 * project
*/

// C libraries
#include<string.h>
#include<stdlib.h>
#include<stdio.h> 
#include<WiFi.h> 
#include <WiFiClientSecure.h>


// ESP32 libraries
#include <Wire.h> 
#include <LiquidCrystal_I2C.h>
#include <RTClib.h>
#include <Keypad.h>
#include <Adafruit_BME280.h>
#include <Adafruit_ADS1X15.h>
#include "driver/gpio.h"

// SIM7600 connection libraries
// #include <SIM76xx.h>          // library by AIS00
// #include <GSMClientSecure.h>  // use SECURE version
#include <PubSubClient.h>  
#include <ArduinoJson.h>

// local storage headers
#include <ESP32IMDB.h>
#include "SPIFFS.h"

// define board separator pins s and s2 mini
#define S 0x01;
#define TIME_SWITCH 0x01;

// IIC pins configuration
#ifndef S
// S2 mini IIC pins
#define IICSDA 8
#define IICSCL 9
#else
// esp32S IIC pins
#define IICSDA 21
#define IICSCL 22  
#endif  


// UART 2 pin defination
#define RXD2 16
#define TXD2 17

// clock interrupt pin
#define CLOCK_INTERRUPT_PIN 4

// GSM UART configuration
HardwareSerial sim7600(2);

// setup coms with sim7600 using AIS library
// SIM76XX SIM7600(16,17,12);

// LCD IIC address 0x27
LiquidCrystal_I2C lcd(0x27,20,4); 

// RTC IIC address
RTC_DS3231 rtc;

// BME280 temp sensor IIC address
Adafruit_BME280 bme;

// ADC sensor IIC address
Adafruit_ADS1115 ads;

// load control pin
#define Load_Control 14
// #define Buzzer_Pin 13

//set up keypad configuration
const byte ROWS = 4;
const byte COLS = 3;

char keys [ROWS][COLS] = {
    {'1' , '2' , '3'},
    {'4' , '5' , '6'},
    {'7' , '8' , '9'},
    {'*' ,'0' , '#' }
};


// Use this when using a keypad
// byte rowpins[ROWS] = {5, 17, 16, 4};
// byte columnpins[COLS] = {0, 2, 15};

// Keypad keypad = Keypad(makeKeymap(keys), rowpins, columnpins, ROWS, COLS);

// volatge divider resistor values
const float R1 = 1000000.0;
const float R2 = 20000.0;

// shunt resistor parameters
const float Current_R = 0.0015;
double consumed_tokens = 0.0;

// set ADC sampling rate
const int ADC_SAMPLE_RATE = 20;
long cummulative_t;

// MQTT server connection details
// char* MQTT_SERVER = "a3d242a271f04d2eb18abaf4d08d4dc1.s1.eu.hivemq.cloud" ;
// int MQTT_PORT =  8883;
// char* MQTT_USER = "Emmanuel";
// char* MQTT_PASS  = "GIZtesting1";
// char* MQTT_CLIENTID = "ESP32S-Hivemq-mqtt";

char* MQTT_SERVER = "7d638e33f88b446db4018e119e89a801.s1.eu.hivemq.cloud" ;
int MQTT_PORT =  8883;
char* MQTT_USER = "hivemq.webclient.1779468247729";
char* MQTT_PASS  = "0fFEr2Ou.J6:&T*qpd8K";
char* MQTT_CLIENTID = "ESP32S-Hivemq-mqtt";

// the metere id is a 20 digit long id number
// TODO store meter id in flash memory?
// start namespace to store data in NVM
// sett_data.begin("GIZ-env", false);

// store meter id in NVM
// de LED pin and purpose
// #define MQTT_ON 18
// #define MQTT_OFF 14
// #define METER_STARTING 5
// #define METER_ERROR 34
// #define METER_ON 19
#define PUSH_BUTTON 34

// Create database instance
ESP32IMDB db;

// local storage settings
const char* DB_FILENAME = "/sensor_data.imdb";

IMDBResult result;
bool Store_Local;
int ID = 1;

char* Meter_ID = "75365883245780414873";

String APN = "safaricom"; 

#define SEALEVELPRESSURE_HPA (1013.25)

// define the mqtt topics that will be used to publish data
// #define ENV_SENSOR_TOPIC "DClogger/environment"
// #define PW_SENSOR_TOPIC "DClogger/parameters"
#define ENV_SENSOR_TOPIC "logger/env"
#define PW_SENSOR_TOPIC "logger/power"

// topics the MQTT will subscribe to
#define LOAD_TOKEN_TOPIC "DClogger/token"
// #define PW_SENSOR_TOPIC "DClogger/"

void switch_load(bool setstatus);


// differentaite between Token and Time based meter
#ifdef TIME_SWITCH
// time switching logic and functions
// callback function for when the alarm is triggered
void Time_Switching()
{
  // switch load off when alarm triggered
  // Serial.println("Switching load off");
  switch_load(true);
} 

// enable RTC alarms to be used as interrupts
void Set_RTC_Time()
{

  // set time when the RTC  lost power
   if ( rtc.lostPower() )
  {

    rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
    Serial.println(__DATE__);
    Serial.println(__TIME__);

    Serial.println("lost power");
  }

  // setup the RTC to be able to set alarms to be used as interrupts
  // disable RTC 32K pin
  rtc.disable32K();

  // set interrupt to trigger using falling edge
  pinMode(CLOCK_INTERRUPT_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(CLOCK_INTERRUPT_PIN), Time_Switching, FALLING);

  // clear alarm 1 and 2
  rtc.clearAlarm(1);
  rtc.clearAlarm(2);

  // stop oscillating signals at SQW pin 
  rtc.writeSqwPinMode(DS3231_OFF);

  // disable alarm 2
  rtc.disableAlarm(2);
}

// set RTC alarm
int Set_RTC_Alarm(int seconds)
{
  // TODO
  // set up cumulative time periods
  // reset SQW and alarm 1 flag

  DateTime alarm_time_set = rtc.now() + TimeSpan(0, 0, 0, seconds);

    Serial.print("Alarm set to ");
  char off[20] = "YYYY:MM:DD hh:mm:ss";
    alarm_time_set.toString(off);
    Serial.println(off);

  if ( !rtc.setAlarm1(rtc.now()+TimeSpan(seconds), DS3231_A1_Hour))
  {
    Serial.println("Error creating alarm");
      return 0;
  }
  else
  {
    Serial.print("Alarm created to happen in: ");
    Serial.print(seconds);
    Serial.println(".");
      return 1;
  }
}

void MQTT_Callback(char* topic, byte* payload, unsigned int length) {
  Serial.print("Message arrived [");
  Serial.print(topic);
  Serial.print("] ");

  String msg = "";
  for (int i = 0; i < length; i++) {
    Serial.print((char)payload[i]);
    msg += (char)payload[i];
  }
  Serial.println();

  // change payload to int
  int t_minutes = msg.toInt();

  //check if alarm is fired
  if ( rtc.alarmFired(1) ) 
  {
      rtc.clearAlarm(1);
      Serial.println(" - Alarm cleared");

      // set alarm
      if(!rtc.setAlarm1(  rtc.now() + TimeSpan(t_minutes * 60 ),DS3231_A1_Hour ))
       {
        Serial.println("Error, alarm wasn't set!");
      }else 
      {
        Serial.println("Load turned on");
        switch_load(false);
        Serial.print("switching load off in ");
        Serial.print(t_minutes * 60);
        Serial.println(" seconds!");
      }
  }
  else
  {
    DateTime alarm1_time = rtc.getAlarm1();

    char alarm1Date[20] = "YYYY:MM:DD hh:mm:ss";
    alarm1_time.toString(alarm1Date);
    Serial.print(" [Alarm1 previously sets off at: ");
    Serial.println(alarm1Date);

    rtc.disableAlarm(1);
    rtc.clearAlarm(1);

    if(!rtc.setAlarm1(  alarm1_time + TimeSpan(t_minutes * 60 ),DS3231_A1_Hour ))
       {
        Serial.println("Error, alarm wasn't set!");
      }else 
      {
        DateTime alarm1_time_new = rtc.getAlarm1();
        switch_load(false);
        char alarm1Date[12] = "DD hh:mm:ss";
        alarm1_time_new.toString(alarm1Date);
        Serial.print(" [Alarm1 now sets off at: ");
        Serial.println(alarm1Date);
      }
  }

}

#else
// Token switching
#include <Preferences.h>
Preferences sett_data;
// sett_data.
float token_balance;
bool Create_alarm_flag;

// fallback function to update nvm every minute
void Update_local_token()
{
  // Set the flag that will be used:
  // i. to create another alarm
  // ii.update token balance
  Create_alarm_flag = true;
}

// set RTC time
void Set_RTC_Time()
{
  // set time when the RTC  lost power
   if ( rtc.lostPower() )
  {

    rtc.adjust(DateTime(F(__DATE__), F(__TIME__)));
    Serial.println("lost power");
  }


  // setup the RTC to be able to set alarms to be used as interrupts
  // disable RTC 32K pin
  rtc.disable32K();

  // set interrupt to trigger using falling edge
  pinMode(CLOCK_INTERRUPT_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(CLOCK_INTERRUPT_PIN), Update_local_token, FALLING);

  // clear alarm 1 and 2
  rtc.clearAlarm(1);
  rtc.clearAlarm(2);

  // stop oscillating signals at SQW pin 
  rtc.writeSqwPinMode(DS3231_OFF);

  // disable alarm 2
  rtc.disableAlarm(2);

  sett_data.begin("meter_details",false);
  bool tk_exists = sett_data.isKey("tk_bal");
  if (!tk_exists )
  {
    Serial.println("Key did not exist");
  sett_data.putFloat("tk_bal",0.8000);
  }
  // insert dummy token bal 
  else
  {
  sett_data.putFloat("tk_bal",0.8000);

  }

  token_balance = sett_data.getFloat("tk_bal",0.0000);
  Serial.print("Token balance is: ");
  Serial.println(token_balance);

  // switch load on if there are tokens remaining
  if (token_balance > 0.0 )
  {
    switch_load (false);
    Serial.println("Load switched on");
  }
}

int Set_RTC_Alarm(int seconds)
{
  // TODO
  // set up cumulative time periods
  // reset SQW and alarm 1 flag

  DateTime alarm_time_set = rtc.now() + TimeSpan(seconds);

    Serial.print("Alarm set to ");
  char off[20] = "YYYY:MM:DD hh:mm:ss";
    alarm_time_set.toString(off);
    Serial.println(off);

  if ( !rtc.setAlarm1(rtc.now()+TimeSpan(seconds), DS3231_A1_Hour))
  {
    Serial.println("Error creating alarm");
      return 0;
  }
  else
  {
    Serial.print("Alarm created to happen in: ");
    Serial.print(seconds);
    Serial.println(".");
      return 1;
  }
}

void MQTT_Callback(char* topic, byte* payload,  unsigned int length) {
  Serial.print("Message arrived [");
  Serial.print(topic);
  Serial.print("] ");

  String msg = "";
  for (int i = 0; i < length; i++) {
    Serial.print((char)payload[i]);
    msg += (char)payload[i];
  }
  Serial.println();
  
  // update token balance
  float loaded_tk = msg.toFloat();
  token_balance = token_balance + loaded_tk;
  sett_data.putFloat("tk_bal",token_balance);
  

}
#endif  


// GSMClientSecure SIM7600_Client;
WiFiClientSecure espClient;
PubSubClient Client(espClient);
