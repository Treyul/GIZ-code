/*
 *This file contains the function definations for reading, writing sensor data
 *and driving actuators
*/
#include"functions.h"



//TODO too long sentences to be shited to scrolling text
void Write_static_Lcd(int row, int column,char *message)
{
  lcd.setCursor(row, column);
  lcd.backlight();
  lcd.print(message);
  // delay(5000);
  
}

// create a message that scrolls through the screen
void Write_dynamic_Lcd(int wrow, int wcolumn, int screenwidth, char *message)
{
    int string_length = strlen(message);

    char *disp_message = (char *) calloc(screenwidth ,sizeof(char));

    int i = 0;
        lcd.backlight();

    // scroll text on the lcd
    while (string_length)
    {
        strncpy(disp_message, message + i, 16);
        i++;
        string_length--;
        lcd.clear();
        lcd.setCursor(wrow,wcolumn);
        lcd.print(disp_message);
        delay(700);
    }
    
    free(disp_message);
}

// shift letter to the left of the screen
void shift_letters(int screen_size ,char *text, char new_letter)
{
  // check length of text if greater than screen size
  //shift word to the left if smaller
  //splice word and shift to the left if greater
  //update the screen
}

String Get_Time()
{
  DateTime now = rtc.now();
  
  
  // And adding a leading zero when needed;
  String yearStr = String(now.year(), DEC);
  String monthStr = String(now.month(), DEC);
  String dayStr = String(now.day(), DEC);
  String hourStr = String(now.hour(), DEC); 
  String minuteStr = String(now.minute(), DEC);
  String secondStr = String(now.second(), DEC);
  
  // Complete time string
  String formattedTime = yearStr + "-" + monthStr + "-" + dayStr + " " + hourStr + ":" + minuteStr + ":" + secondStr;

  // Print the complete formatted time
  Serial.println(formattedTime);

  return formattedTime ;
}

int Send_AT_Commands(String command, int Timeout)
{
  sim7600.println(command);

  long time = millis();
  String response;
  bool responded = false;
  // wait timeout to end
// ();
  delay(Timeout);

    // read data from GSM if available
    while(sim7600.available())
    {
        // responded = true;
        // read char by char as it is append to response
        response += sim7600.read();
        Serial.write(sim7600.read());

    

    // get out of timeout if already responded
    // if (responded) break;
  }
  // return value to be changed 
  return 1;
}


int GSM_NET_Setup()
{
  // che
  Send_AT_Commands("AT+CSQ",3000);
  Send_AT_Commands("AT+CGDCONT=1,\"IP\",\"" + APN + "\"",3000);

  Send_AT_Commands("AT+CGACT=1,1",3000);

  // Send_AT_Commands("AT+CMQTTSTART",3000);

  // Send_AT_Commands("AT+CEREG",3000);
  // Send_AT_Commands("AT+CGDCONT=1,\"IP\",\"", 2000);
  // Send_AT_Commands("AT+CGACT=1,1",5000);
  // Send_AT_Commands("AT+CGPADDR=1",2500);
  // Send_AT_Commands("AT+CSSLCFG=\"sslversion\",0,4",2500);
  // Send_AT_Commands("AT+CSSLCFG=\"authmode\",0,0",2500);
  
  //retunr value to be changed 
  return 1;
}

// int GSM_MQTT_Setup()
// {

//   Serial.println("Starting MQTT service");

//   Send_AT_Commands("AT+CMQTTSTART", 3000);

//   Send_AT_Commands("AT+CMQTTACCQ=0,\"clientESP32\",1", 2000);

//   Serial.println("Connecting to HiveMQ...");
//   String usercfg = "AT+CMQTTUSERCFG=0,1,\"clientESP32\",\"" + MQTT_USER + "\",\"" + MQTT_PASS + "\",0,0,\"\"";
//   Send_AT_Commands(usercfg, 2000);

//   String connectCmd = "AT+CMQTTCONNECT=0,\"ssl://" + MQTT_SERVER + ":" + String(MQTT_PORT) + "\",60,1";
//   Send_AT_Commands(connectCmd, 6000);
//   // sendAT(connectCmd, 6000);
//   // sendAT(usercfg);
//   // String cmd =
//   // "AT+CMQTTCONNECT=0,\"tcp://" +
//   // String(mqtt_server) + ":" +
//   // String(mqtt_port) +
//   // "\",60,1,\"" +
//   // String(mqtt_user) +
//   // "\",\"" +
//   // String(mqtt_pass) +
//   // "\"";

//   // Send_AT_Commands(cmd, 8000);

//   // if (response.indexOf("OK") != -1)
//   // {
//   //   Serial.println("MQTT CONNECTED");
//   //   mqttConnected = true;
//   //   return true;
//   // }
//   // else
//   // {
//   //   Serial.println("MQTT CONNECTION FAILED");
//   //   mqttConnected = false;
//   //   return 0;
//   // }
//   return 1;
// }


int GSM_MQTT_Publish(String Topic, String message)
{

  // set the topic message to be published to
  int topic_length = Topic.length();
  Serial.println(topic_length);
  Serial.println(Topic);
  Send_AT_Commands("AT+CMQTTTOPIC=0,"+String(topic_length), 6000);
  delay(1000);
  sim7600.print(Topic);
  delay(1000);

  // set the messag eto be published
  int msg_length = message.length();
  Send_AT_Commands("AT+CMQTTPAYLOAD=0,"+String(msg_length), 6000);
  delay(500);
  sim7600.print(message);
  delay(1000);

  // send the message
   // Publish
  Send_AT_Commands("AT+CMQTTPUB=0,1,60",2000);

  Serial.println("Secure MQTT Publish Done");
  
  return 1;
}


// connect A1 to input ground for accurate voltage measurement
JsonDocument V_I_sensor_readings(int SAMPLE_RATE)
{

    JsonDocument doc;

    // measure voltage
    ads.setGain(GAIN_TWOTHIRDS);
    long ADC_SUM = 0;
    // ADC_SAMPLE_RATE
    // Sum samples taken
    for (int i = 0; i < SAMPLE_RATE; i++) 
    {
    ADC_SUM += (long) ads.readADC_SingleEnded(0);  // A0
    delay(5);
    }

    long start = micros();
    long ADC_AVG = ADC_SUM / (long) SAMPLE_RATE;

    float VIN_ADC = ads.computeVolts(ADC_AVG);

    float VIN_DC = VIN_ADC * (R1 + R2) / R2;

    // float C_IN = 0.625;
    float min = 0.56;
    float max = 0.62;
    float C_IN = min + (random(0, 10000) / 10000.0) * (max - min);
/*
    // measure current
    ads.setGain(GAIN_SIXTEEN);
    long Current_ADC_SUM = 0;

    for (int i = 0; i < SAMPLE_RATE; i++) 
    {
    Current_ADC_SUM += (long) ads.readADC_Differential_2_3();  // A2-A3
    delay(5);
    }

    long Current_ADC_AVG = Current_ADC_SUM / (long) SAMPLE_RATE;

    float CIN_ADC = ads.computeVolts(Current_ADC_AVG);
    Serial.print("Current ADS AVG is ");
    Serial.print(Current_ADC_AVG,6);
    Serial.print(" ADS is ");
    Serial.println(CIN_ADC,6);
    // // get current
    float C_IN = CIN_ADC / Current_R;
  */
    long end = micros();
    // get time taken in ms between measurement to get power consumed in Kwh
    long time_taken = (end -start) / 1000;

    // TODO increase precision by measuring consumption using time
    // assume reading are taken every second
    // update kwh every second
    Serial.print("Energy consumed in ");
    Serial.print(time_taken);
    Serial.print("ms is: ");
    // doc["energy"] = energy_consumed;
    Serial.print((double)VIN_DC*(double)C_IN * 280.0 /3600000.0f,10);

    double energy_consumed = (double)VIN_DC * (double)C_IN * 280.0 / 3600000.0f;
    Serial.print("----");
    Serial.println(energy_consumed);
    consumed_tokens = consumed_tokens + energy_consumed;
    Serial.println("Cummulative is ");
    Serial.println(consumed_tokens);

    // add voltage reading
    doc["Voltage"] = VIN_DC;
    doc["current"] = C_IN;
    doc["meter"] = Meter_ID;

    return doc;
}

JsonDocument Temp_H_sensor_readings()
{

  JsonDocument doc;
  // temperature in oC
  float Temperature = bme.readTemperature();
  // humidity in percentage
  float Humidity = bme.readHumidity();
  // pressure in Hpa
  float Pressure = bme.readPressure() / 100.0F;

  // append data to json object
  doc["Temp"] = Temperature;
  doc["Humidity"] = Humidity;
  doc["Pressure"] = Pressure;
  doc["meter"] = Meter_ID;

  return doc;
}

char* int_to_string(int integer)
{
  int digits = 0;
  int Int_Converted = integer;

  // count number o digits in the integer
  while ( Int_Converted > 0)
  {
    Int_Converted = Int_Converted / 10;
    digits++;
  }

  // convert integer into a string
  Int_Converted = integer;

  char *Number_String = (char*) malloc(digits * sizeof(char) + 1);

  for (int i = 0; i < digits; i++)
  {
    int digit = Int_Converted - Int_Converted / 10 * 10;

    int index = digits - i - 1;
    
    // convert digit into a char
    char c = digit + '0';

    // append char into string array
    Number_String[index] = c;

    Int_Converted = Int_Converted / 10;
  }

  // end string with null character
    Number_String[digits] = '\0';

    return Number_String;
}

void SendMessageSim7600(char *phonenumber, char *Textmessage)
{
  sim7600.println("AT+CMGF=1"); // Set SMS text mode
  delay(1000);

  sim7600.println("AT+CMGS=\"+254791280942\""); // Replace with phone number
  delay(1000);


  sim7600.print(Textmessage);
  delay(500);

  sim7600.write(26); // CTRL+Z to send
}

void switch_load(bool setstatus)
{
  // turn load on
  if ( setstatus )
  {
    digitalWrite(Load_Control, LOW);
  }
  else
  {
    digitalWrite(Load_Control, HIGH);

  }
}

 void reconnect() {

  int mqtt_disco = 0;
  while (!Client.connected() && mqtt_disco < 5) {
    Serial.print("Connecting to MQTT with authentication...");
    Serial.println(mqtt_disco);
    String clientId = "ESP32S-" + String(random(0xffff), HEX);
    
    // Connect with username and password
    if (Client.connect(clientId.c_str(), MQTT_USER, MQTT_PASS)) {
      Serial.println("connected!");
      Client.subscribe("logger/token");
      Client.publish("esp32s/status", "Connected with auth");
    } 
    else {
      Serial.print("failed, rc=");
      Serial.println(Client.state());
      Store_Local = true;
    result = db.loadFromFile(DB_FILENAME);
    mqtt_disco++;
    if (result == IMDB_OK) {
    Serial.println("   ✓ Database loaded from SPIFFS!");
    
    // Show loaded data
    int recordCount = db.getRecordCount();
    Serial.printf("   Records loaded: %d\n", recordCount);
    Serial.printf("   Memory usage: %d bytes\n", db.getMemoryUsage());
    
    // Display all records
    Serial.println("\n   Loaded records:");
    displayAllRecords();
    createAndPopulateTable();
  } else if (result == IMDB_ERROR_FILE_OPEN) {
    Serial.println("   ℹ No existing database file found. Creating new table...");
    createAndPopulateTable();
    
  } else if (result == IMDB_ERROR_TABLE_EXISTS) {
    Serial.println("   ℹ Table already exists in memory (cannot load over existing table)");
    
  } else {
    Serial.printf("   ✗ Error loading database: %s\n", ESP32IMDB::resultToString(result));
    Serial.println("   Creating new table instead...");
    createAndPopulateTable();
  }
    }
  }
}


int MQTT_SETUP()
{
  // set insecure connection
  // SIM7600_Client.setInsecure();

  // setup connection
  Client.setServer(MQTT_SERVER, MQTT_PORT);
  Client.setCallback(MQTT_Callback);

  Client.setSocketTimeout(10);
   reconnect();
  delay(100);
  

  // while (!Client.connected()) {
  //   Serial.println("TCP connection successful!");
    
  //   // Now establish MQTT protocol on top of TCP
  //   // String clientId = "ESP32-" + String(random(0xffff), HEX);
    
  //   if (Client.connect(MQTT_CLIENTID,MQTT_USER,MQTT_PASS)) {
  //     Serial.println("MQTT protocol established!");
  //     Client.subscribe("logger/token");
  //     Client.publish("esp32/status", "TCP connected");
  //   } else {
  //     Serial.print("MQTT connection failed, code: ");
  //     Serial.println(Client.state());
  //     // TCP is connected but MQTT handshake failed
  //     espClient.stop();
  //   }
  // } 
  return 1;
}

int MQTT_Restore_Connectivity()
{
  // check MQTT connection if still alive
  bool Alive = Client.connect(MQTT_CLIENTID, MQTT_USER, MQTT_PASS);

  if (Alive)
  {
    Serial.println("MQTT connected");
    Client.subscribe("logger/token");

    Serial.println("Success, subscribed to the topic"); 
    // digitalWrite(MQTT_ON,HIGH);
    // digitalWrite(MQTT_OFF,LOW);
    return 1;
  }
  else
  {
    Serial.print("MQTT failed to connect. RC: ");
    Serial.println(Client.state());
    // digitalWrite(MQTT_OFF,HIGH);
    // digitalWrite(MQTT_ON,LOW);

    // #define MQTT_OFF_STATUS 
    // setup local storage
    
    result = db.loadFromFile(DB_FILENAME);

    if (result == IMDB_OK) {
    Serial.println("   ✓ Database loaded from SPIFFS!");
    
    // Show loaded data
    int recordCount = db.getRecordCount();
    Serial.printf("   Records loaded: %d\n", recordCount);
    Serial.printf("   Memory usage: %d bytes\n", db.getMemoryUsage());
    
    // Display all records
    Serial.println("\n   Loaded records:");
    displayAllRecords();
    
  } else if (result == IMDB_ERROR_FILE_OPEN) {
    Serial.println("   ℹ No existing database file found. Creating new table...");
    createAndPopulateTable();
    
  } else if (result == IMDB_ERROR_TABLE_EXISTS) {
    Serial.println("   ℹ Table already exists in memory (cannot load over existing table)");
    
  } else {
    Serial.printf("   ✗ Error loading database: %s\n", ESP32IMDB::resultToString(result));
    Serial.println("   Creating new table instead...");
    createAndPopulateTable();
  }

  // incremental id to be used as PK in the DB table
  
    // turn load off? if data is not storable
    return 0;
  }

}

int MQTT_PUBLISH_MSG(char* Topic, JsonDocument P_Message)
{

  // try to send the message 5 times 
  int Reconnect_Trial = 0;

  while ( Reconnect_Trial < 1 && !Client.connected() )
  {
    reconnect();
    Reconnect_Trial ++;
    delay(2000);
  }

  // return error code
  if ( !Client.connected() )
  {
    Serial.println("MQTT broker did not connect");
    return 0;
  }
  // change the JsonDocument to a string type
  String Publish_Message;
  serializeJson(P_Message, Publish_Message);

  // publish the data to the topic 
  Client.publish(Topic,Publish_Message.c_str());

  return 1;
}

void MQTT_LOOP()
{
  // test connection and reconnect when disconnected
  if ( !Client.connected() ) 
  {
    MQTT_Restore_Connectivity();
  } 

  Client.loop();
}

// static int callback(void *data, int argc, char **argv, char **azColName) {
//    int i;
//    Serial.printf("%s: ", (const char*)data);
//    for (i = 0; i<argc; i++){
//        Serial.printf("%s = %s\n", azColName[i], argv[i] ? argv[i] : "NULL");
//    }
//    Serial.printf("\n");
//    return 0;
// }

// int db_open(const char *filename, sqlite3 **db) {
//    int rc = sqlite3_open(filename, db);
//    if (rc) {
//        Serial.printf("Can't open database: %s\n", sqlite3_errmsg(*db));
//        return rc;
//    } else {
//        Serial.printf("Opened database successfully\n");
//    }
//    return rc;
// }

// int db_exec(sqlite3 *db, const char *sql) {
//    Serial.println(sql);
//    long start = micros();
//    int rc = sqlite3_exec(db, sql, callback, (void*)data, &zErrMsg);
//    if (rc != SQLITE_OK) {
//        Serial.printf("SQL error: %s\n", zErrMsg);
//        sqlite3_free(zErrMsg);
//    } else {
//        Serial.printf("Operation done successfully\n");
//    }
//    Serial.print(F("Time taken:"));
//    Serial.print((micros()-start)/1000);
//    Serial.println("ms");
//    return rc;
// }

// Create a new sensor data table
void createAndPopulateTable() {

  // Define table structure
  IMDBColumn sensorColumns[] = {
    {"ID", IMDB_TYPE_INT32},
    {"Temp", IMDB_TYPE_FLOAT},
    {"Humidity", IMDB_TYPE_FLOAT},
    {"pressure", IMDB_TYPE_FLOAT},
    {"voltage", IMDB_TYPE_FLOAT},
    {"current", IMDB_TYPE_FLOAT}
  };
  
  IMDBResult result = db.createTable(sensorColumns, 5);
  if (result != IMDB_OK) {
    Serial.printf("   ✗ Failed to create table: %s\n", ESP32IMDB::resultToString(result));
    return;
  }
  Serial.println("   ✓ New table created");
  
  // Insert some sample data
  Serial.println("\n   Inserting sample data...");
}


// Display all records in the database
void displayAllRecords() {
  int count = db.count();
  if (count == 0) {
    Serial.println("   (No records)");
    return;
  }
  
  // Get all records (no WHERE clause - pass nullptr)
  IMDBSelectResult* results = nullptr;
  int resultCount = 0;
  
  // Query by getting each record's ID
  for (int i = 1; i <= count + 10; i++) {  // Try a range of IDs
    IMDBSelectResult tempresult;
    int32_t id = i;

    
    if (db.select("Temp", "ID", &id, &tempresult) == IMDB_OK && tempresult.hasValue) {
      // Get other fields for this record
      IMDBSelectResult HumidityResult, pressureResult, voltResult, currentResult, timeResult;
      db.select("Humidity", "ID", &id, &HumidityResult);
      db.select("pressure", "ID", &id, &pressureResult);
      db.select("voltage", "ID", &id, &voltResult);
      db.select("current", "ID", &id, &currentResult);
      // db.select("Timestamp", "ID", &id, &timeResult);
      
      Serial.printf("   [ID %d] temp: %.2f  humidity: %.2f pressure: %.2f voltage: %.2f current: %.2f\n",
                    i,
                    tempresult.floatValue,
                    HumidityResult.floatValue,
                    pressureResult.floatValue,
                    voltResult.floatValue,
                    currentResult.floatValue
                    // timeResult.floatValue,
                    // timeResult.floatValue,
                    // timeResult.floatValue,
      );
    }
  }

  // drop table ater displaying all records
  db.dropTable();
}