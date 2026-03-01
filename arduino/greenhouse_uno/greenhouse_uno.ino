#include <DHT.h>
#include <Servo.h>

// Sensors:
// - DHT11 (air temperature + humidity) on D4
// - Photoresistor (light) on A0

#define DHTPIN 4          // Confirmed working on D4
#define DHTTYPE DHT11
#define LDR_PIN A0
#define VENT_SERVO_PIN 10
#define SHADE_SERVO_PIN 11

DHT dht(DHTPIN, DHTTYPE);
Servo ventServo;
Servo shadeServo;

const unsigned long SAMPLE_INTERVAL_MS = 3000;
unsigned long lastSampleMs = 0;

void setup() {
  Serial.begin(115200);
  delay(2000);
  dht.begin();
  ventServo.attach(VENT_SERVO_PIN);
  ventServo.write(0);
  
  shadeServo.attach(SHADE_SERVO_PIN);
  shadeServo.write(20); // Start with shade open
}

void loop() {
  handleCommand();

  unsigned long now = millis();
  if (now - lastSampleMs >= SAMPLE_INTERVAL_MS) {
    lastSampleMs = now;
    sendReading();
  }
}

void handleCommand() {
  if (!Serial.available()) {
    return;
  }

  String command = Serial.readStringUntil('\n');
  command.trim();
  command.toLowerCase();
  if (command.length() == 0) {
    return;
  }

  if (command == "open vent") {
    ventServo.write(90);
    Serial.println("{\"type\":\"event\",\"message\":\"open vent -> servo 90\"}");
    return;
  }

  if (command == "close vent") {
    ventServo.write(0);
    Serial.println("{\"type\":\"event\",\"message\":\"close vent -> servo 0\"}");
    return;
  }

  if (command == "open shade") {
    shadeServo.write(20);
    Serial.println("{\"type\":\"event\",\"message\":\"open shade -> servo 0\"}");
    return;
  }

  if (command == "close shade") {
    shadeServo.write(110);
    Serial.println("{\"type\":\"event\",\"message\":\"close shade -> servo 90\"}");
    return;
  }

  if (command == "water") {
    Serial.println("{\"type\":\"event\",\"message\":\"water placeholder\"}");
  }
}

void sendReading() {
  float humidity = dht.readHumidity();
  float temperatureC = dht.readTemperature();

  if (isnan(humidity) || isnan(temperatureC)) {
    humidity = -1;
    temperatureC = -1;
  }

  int rawLight = analogRead(LDR_PIN);
  int lightPct = map(rawLight, 0, 1023, 0, 100);
  lightPct = constrain(lightPct, 0, 100);

  String payload = "{\"type\":\"reading\",\"timestamp\":\"" + isoTimestampFallback() + "\"";
  payload += ",\"temperature_c\":" + String(temperatureC, 1);
  payload += ",\"humidity_pct\":" + String(humidity, 1);
  payload += ",\"light_pct\":" + String(lightPct);
  payload += "}";
  Serial.println(payload);
}

String isoTimestampFallback() {
  unsigned long seconds = millis() / 1000;
  return String("uptime-") + String(seconds);
}