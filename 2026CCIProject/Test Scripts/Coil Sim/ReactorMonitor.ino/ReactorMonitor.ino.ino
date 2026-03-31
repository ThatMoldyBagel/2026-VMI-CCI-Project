#include <LiquidCrystal.h>

// LCD pin connections
LiquidCrystal lcd(12, 11, 5, 4, 3, 2);

// LED pins
const int GREEN_LED = 8;
const int YELLOW_LED = 9;
const int RED_LED = 10;

// Status constants
const float TEMP_WARNING = 450.0;
const float TEMP_CRITICAL = 700.0;
const float TEMP_MELTDOWN = 1200.0;

// Variables
float temperature = 285.0;
String status = "NORMAL";
bool meltdown = false;
bool pumpOn = false;

// Meltdown strobe timing
unsigned long lastStrobe = 0;
bool strobeState = false;
const int STROBE_INTERVAL = 250; // milliseconds

void setup() {
  Serial.begin(9600);
  
  // Initialize LCD
  lcd.begin(16, 2);
  lcd.print("Reactor Monitor");
  lcd.setCursor(0, 1);
  lcd.print("Initializing...");
  
  // Initialize LED pins
  pinMode(GREEN_LED, OUTPUT);
  pinMode(YELLOW_LED, OUTPUT);
  pinMode(RED_LED, OUTPUT);
  
  // Turn off all LEDs
  digitalWrite(GREEN_LED, LOW);
  digitalWrite(YELLOW_LED, LOW);
  digitalWrite(RED_LED, LOW);
  
  delay(2000);
  lcd.clear();
}

void loop() {
  // Check for serial data
  if (Serial.available()) {
    String data = Serial.readStringUntil('\n');
    parseData(data);
  }
  
  // Update display
  updateLCD();
  updateLEDs();
  
  delay(100);
}

void parseData(String data) {
  // Expected format: "TEMP:285.0,STATUS:NORMAL,MELTDOWN:0,PUMP:1"
  data.trim();
  
  int tempIndex = data.indexOf("TEMP:");
  int statusIndex = data.indexOf("STATUS:");
  int meltdownIndex = data.indexOf("MELTDOWN:");
  int pumpIndex = data.indexOf("PUMP:");
  
  if (tempIndex != -1) {
    int commaIndex = data.indexOf(',', tempIndex);
    if (commaIndex == -1) commaIndex = data.length();
    temperature = data.substring(tempIndex + 5, commaIndex).toFloat();
  }
  
  if (statusIndex != -1) {
    int commaIndex = data.indexOf(',', statusIndex);
    if (commaIndex == -1) commaIndex = data.length();
    status = data.substring(statusIndex + 7, commaIndex);
  }
  
  if (meltdownIndex != -1) {
    int commaIndex = data.indexOf(',', meltdownIndex);
    if (commaIndex == -1) commaIndex = data.length();
    meltdown = (data.substring(meltdownIndex + 9, commaIndex) == "1");
  }
  
  if (pumpIndex != -1) {
    pumpOn = (data.substring(pumpIndex + 5) == "1");
  }
}

void updateLCD() {
  // Clear the display first
  lcd.clear();
  
  // Line 1: Temperature
  lcd.setCursor(0, 0);
  lcd.print("Temp: ");
  lcd.print(temperature, 1);
  lcd.print("C");
  
  // Line 2: Status and Pump
  lcd.setCursor(0, 1);
  
  // Format the second line to fit 16 characters
  String line2 = status;
  if (pumpOn) {
    line2 += " PUMP:ON";
  } else {
    line2 += " PUMP:OFF";
  }
  
  // Pad or truncate to exactly 16 characters
  while (line2.length() < 16) {
    line2 += " ";
  }
  if (line2.length() > 16) {
    line2 = line2.substring(0, 16);
  }
  
  lcd.print(line2);
}

void updateLEDs() {
  // Turn off all LEDs first
  digitalWrite(GREEN_LED, LOW);
  digitalWrite(YELLOW_LED, LOW);
  digitalWrite(RED_LED, LOW);
  
  if (meltdown) {
    // Strobe red LED for meltdown
    unsigned long currentTime = millis();
    if (currentTime - lastStrobe >= STROBE_INTERVAL) {
      strobeState = !strobeState;
      digitalWrite(RED_LED, strobeState ? HIGH : LOW);
      lastStrobe = currentTime;
    }
  } else if (status == "CRITICAL") {
    digitalWrite(RED_LED, HIGH);
  } else if (status == "WARNING") {
    digitalWrite(YELLOW_LED, HIGH);
  } else { // NORMAL
    digitalWrite(GREEN_LED, HIGH);
  }
}