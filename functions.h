/*
 * This file contains the function declaration that are used throghout the project.
 * All functions are therefore to be explicitly defined here 
*/
#include"pinout.h"

#ifndef func_GUARD_H
#define func_GUARD_H
#endif


// write a display message to the lcd
void Write_static_Lcd(int row, int column,char *message);
void Write_dynamic_Lcd(int wrow, int wcolumn, int screenwidth, char *message);
void shift_letters(int screen_size ,char *text, char new_letter);

// TODO implement message queing in displaying text to lcd using a tree


// TODO set RTC time
// check if RTC lost power and set the time
// void Set_RTC_Time();
String Get_Time();
// int Set_RTC_Alarm(int seconds);
// void Time_Switching();

// sim7600 
char  *GetGPSLocation();
void SendMessageSim7600(char *phonenumber, char *Textmessage);


// Voltage and current measurement
JsonDocument V_I_sensor_readings(int SAMPLE_RATE);
JsonDocument Temp_H_sensor_readings();
int format_sensor_data();
int Send_Sensor_Data();
int GSM_Restore_Connectivity();


int Check_Tokens();
int Send_AT_Commands(String command, int Timeout);
char *gsmerrno();

// MQTT connection using AT commands
int GSM_NET_Setup();
int GSM_MQTT_Setup();
int GSM_MQTT_Publish(String Topic, String message);

// MQTT connection using AIS lib
int MQTT_SETUP();
int MQTT_PUBLISH_MSG(String Topic, String Message);
int MQTT_Subscribe(String Topic);
int MQTT_Restore_Connectivity();

char* int_to_string(int integer);



// SD file storage and management.
// extern void sim_setup();
// local storage setup 
// int db_open(const char *filename, sqlite3 **db);
// static int callback(void *data, int argc, char **argv, char **azColName);
// int db_exec(sqlite3 *db, const char *sql);

void displayAllRecords();
void createAndPopulateTable() ;