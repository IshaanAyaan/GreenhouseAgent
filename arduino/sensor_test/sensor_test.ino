#include <DHT.h>

// Bare-minimum sensor test sketch.
// Open Serial Monitor at 115200 baud to see values every 2 seconds.
//
// Wiring:
//   DHT11  DATA  -> D2  (+ 10k pull-up to 5V recommended)
//   Photoresistor -> A0  (voltage divider with 10k to GND)
//   Soil temperature sensor -> A1
//   Soil moisture sensor -> A2

#define DHTPIN 2
#define DHTTYPE DHT11
#define LDR_PIN A0
#define SOIL_TEMP_PIN A1
#define SOIL_MOISTURE_PIN A2

DHT dht(DHTPIN, DHTTYPE);

void setup() {
  Serial.begin(115200);
  dht.begin();
  Serial.println("=== Sensor Test ===");
  Serial.println("DHT11 on D2, Photoresistor on A0, Soil Temp on A1, Soil Moisture on A2");
  Serial.println("Readings every 2 seconds...\n");
}

float mapSoilTempC(int raw) {
  return (raw / 1023.0) * 50.0;
}

int mapSoilMoisturePct(int raw) {
  int pct = map(raw, 1023, 0, 0, 100);
  return constrain(pct, 0, 100);
}

void loop() {
  float humidity = dht.readHumidity();
  float tempC = dht.readTemperature();
  float tempF = dht.readTemperature(true);
  int rawLight = analogRead(LDR_PIN);
  int lightPct = map(rawLight, 0, 1023, 0, 100);
  int rawSoilTemp = analogRead(SOIL_TEMP_PIN);
  int rawSoilMoisture = analogRead(SOIL_MOISTURE_PIN);
  float soilTempC = mapSoilTempC(rawSoilTemp);
  int soilMoisturePct = mapSoilMoisturePct(rawSoilMoisture);

  Serial.print("Temp: ");
  if (isnan(tempC)) {
    Serial.print("ERR");
  } else {
    Serial.print(tempC, 1);
    Serial.print(" C / ");
    Serial.print(tempF, 1);
    Serial.print(" F");
  }

  Serial.print("  |  Humidity: ");
  if (isnan(humidity)) {
    Serial.print("ERR");
  } else {
    Serial.print(humidity, 1);
    Serial.print(" %");
  }

  Serial.print("  |  Light: ");
  Serial.print(lightPct);
  Serial.print(" % (raw ");
  Serial.print(rawLight);
  Serial.print(")");

  Serial.print("  |  Soil Temp: ");
  Serial.print(soilTempC, 1);
  Serial.print(" C");

  Serial.print("  |  Soil Moisture: ");
  Serial.print(soilMoisturePct);
  Serial.println(" %");

  delay(2000);
}
