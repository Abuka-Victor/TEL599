// ===================================================================
// TEL 599  -  Phase 0, node A: 915 MHz LoRa telemetry beacon
// Victor C. Abuka (231398)
//
// Stands in for the drone. Sends the 13-byte telemetry packet defined
// in Table 2 of the interim report every BEACON_MS milliseconds.
//
// Board:   ESP32-S3 Dev Module   (Tools > Board > esp32 > ESP32S3 Dev Module)
//          PSRAM: "OPI PSRAM"    USB CDC On Boot: "Disabled" (UART port)
// Library: Sketch > Include Library > Manage Libraries > "LoRa" by Sandeep Mistry
// ===================================================================

#include <SPI.h>
#include <LoRa.h>

// ---- pin map: avoids GPIO33-37 (octal PSRAM on N16R8) and 0/45/46 (strapping)
#define PIN_SCK   12
#define PIN_MISO  13
#define PIN_MOSI  11
#define PIN_CS    10
#define PIN_RST    9
#define PIN_DIO0   8

#define LORA_FREQ   915E6
#define LORA_SF     7        // spreading factor
#define LORA_BW     125E3    // bandwidth
#define LORA_CR     5        // coding rate 4/5
#define LORA_POWER  14       // dBm, keep low on a 1S LiPo
#define LORA_SYNC   0x34     // private sync word: ignores foreign traffic

#define BEACON_MS   150
#define NODE_ID     0xA7

uint16_t seq = 0;

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println(F("# TEL599 LoRa beacon (node A)"));

  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_CS);
  LoRa.setPins(PIN_CS, PIN_RST, PIN_DIO0);

  if (!LoRa.begin(LORA_FREQ)) {
    Serial.println(F("# FATAL: LoRa.begin() failed - check wiring, RST and DIO0"));
    while (true) delay(1000);
  }
  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW);
  LoRa.setCodingRate4(LORA_CR);
  LoRa.setTxPower(LORA_POWER);
  LoRa.setSyncWord(LORA_SYNC);
  LoRa.enableCrc();

  Serial.print(F("# up: 915 MHz SF")); Serial.print(LORA_SF);
  Serial.print(F(" BW125k CR4/5 ")); Serial.print(LORA_POWER); Serial.println(F(" dBm"));
}

// CRC-8, polynomial 0x07
uint8_t crc8(const uint8_t *d, size_t n) {
  uint8_t c = 0x00;
  for (size_t i = 0; i < n; i++) {
    c ^= d[i];
    for (uint8_t b = 0; b < 8; b++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x07) : (uint8_t)(c << 1);
  }
  return c;
}

void loop() {
  uint8_t pkt[13];
  // --- stand-ins until the LiteWing flight stack supplies real values ---
  uint16_t vbat_mv = 3900;
  int16_t  roll = 0, pitch = 0, yaw = 0;

  pkt[0]  = NODE_ID;
  pkt[1]  = (uint8_t)(seq >> 8);      pkt[2]  = (uint8_t)(seq & 0xFF);
  pkt[3]  = (uint8_t)(vbat_mv >> 8);  pkt[4]  = (uint8_t)(vbat_mv & 0xFF);
  pkt[5]  = (uint8_t)(roll  >> 8);    pkt[6]  = (uint8_t)(roll  & 0xFF);
  pkt[7]  = (uint8_t)(pitch >> 8);    pkt[8]  = (uint8_t)(pitch & 0xFF);
  pkt[9]  = (uint8_t)(yaw   >> 8);    pkt[10] = (uint8_t)(yaw   & 0xFF);
  pkt[11] = (uint8_t)LORA_POWER;
  pkt[12] = crc8(pkt, 12);

  LoRa.beginPacket();
  LoRa.write(pkt, sizeof(pkt));
  LoRa.endPacket();                    // blocking

  if ((seq % 20) == 0) { Serial.print(F("# tx seq=")); Serial.println(seq); }
  seq++;
  delay(BEACON_MS);
}
