// ===================================================================
// TEL 599  -  Stage 4: 915 MHz LoRa telemetry beacon ON THE LITEWING DRONE
// Victor C. Abuka (231398)
//
// Runs on the LiteWing's own ESP32-S3 with the LoRa module wired to the
// left-hand headers. Sends the same 13-byte packet as the bench beacon, so
// the existing ground-station logger (02_lora_rx_logger) receives it unchanged.
//
// WARNING: uploading this REPLACES the LiteWing flight firmware. The drone
// will not fly until the LiteWing firmware is flashed back. Props OFF.
//
// Board:   ESP32-S3 Dev Module   (Tools > Board > esp32 > ESP32S3 Dev Module)
//          PSRAM: "Disabled"     USB CDC On Boot: "Disabled" (LiteWing uses a CH340 USB chip)
// Library: Sketch > Include Library > Manage Libraries > "LoRa" by Sandeep Mistry
// ===================================================================

#include <SPI.h>
#include <LoRa.h>

// ---- pin map: LiteWing left-hand headers (see Stage 4 wiring table)
#define PIN_SCK   16   // IO16 -> SCK
#define PIN_MISO  18   // IO18 -> MISO
#define PIN_MOSI  17   // IO17 -> MOSI
#define PIN_CS    15   // IO15 -> NSS
#define PIN_RST   13   // IO13 -> RESET
#define PIN_DIO0  19   // IO19 -> DIO0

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
  Serial.println(F("# TEL599 LoRa beacon on LiteWing drone"));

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
  // --- fixed values: this sketch does not run the flight stack ---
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
