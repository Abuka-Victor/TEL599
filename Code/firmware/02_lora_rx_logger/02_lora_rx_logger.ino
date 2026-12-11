// ===================================================================
// TEL 599  -  Phase 0, node B: ground-station receiver + CSV logger
// Victor C. Abuka (231398)
//
// This is the measurement instrument the whole project rests on.
// Every beamforming claim in Chapter 4 comes out of this CSV.
//
// Prints one line per received packet:
//   t_ms,seq,rssi,snr,vbat_mv,roll,pitch,yaw,crc_ok
// and a "#PDR" summary line every STATS_MS.
//
// Capture it with:
//   screen /dev/ttyUSB0 115200 | tee phase0_run1.csv         (mac/linux)
//   or the Arduino IDE serial monitor, copy-paste into a file
// ===================================================================

#include <SPI.h>
#include <LoRa.h>

#define PIN_SCK   12
#define PIN_MISO  13
#define PIN_MOSI  11
#define PIN_CS    10
#define PIN_RST    9
#define PIN_DIO0   8

#define LORA_FREQ   915E6
#define LORA_SF     7
#define LORA_BW     125E3
#define LORA_CR     5
#define LORA_SYNC   0x34
#define NODE_ID     0xA7

#define STATS_MS    5000

uint32_t n_rx = 0, n_crc_bad = 0;
uint16_t seq_first = 0, seq_last = 0;
bool     have_first = false;
uint32_t t_stats = 0;
float    rssi_sum = 0, snr_sum = 0;

uint8_t crc8(const uint8_t *d, size_t n) {
  uint8_t c = 0x00;
  for (size_t i = 0; i < n; i++) {
    c ^= d[i];
    for (uint8_t b = 0; b < 8; b++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x07) : (uint8_t)(c << 1);
  }
  return c;
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_CS);
  LoRa.setPins(PIN_CS, PIN_RST, PIN_DIO0);

  if (!LoRa.begin(LORA_FREQ)) {
    Serial.println(F("# FATAL: LoRa.begin() failed"));
    while (true) delay(1000);
  }
  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW);
  LoRa.setCodingRate4(LORA_CR);
  LoRa.setSyncWord(LORA_SYNC);
  LoRa.enableCrc();
  LoRa.receive();

  Serial.println(F("# TEL599 ground-station logger"));
  Serial.println(F("t_ms,seq,rssi,snr,vbat_mv,roll,pitch,yaw,crc_ok"));
  t_stats = millis();
}

void loop() {
  int sz = LoRa.parsePacket();
  if (sz == 13) {
    uint8_t p[13];
    for (int i = 0; i < 13; i++) p[i] = LoRa.read();

    if (p[0] == NODE_ID) {
      bool ok = (crc8(p, 12) == p[12]);
      uint16_t seq  = ((uint16_t)p[1] << 8) | p[2];
      uint16_t vbat = ((uint16_t)p[3] << 8) | p[4];
      int16_t  rol  = (int16_t)(((uint16_t)p[5] << 8) | p[6]);
      int16_t  pit  = (int16_t)(((uint16_t)p[7] << 8) | p[8]);
      int16_t  yaw  = (int16_t)(((uint16_t)p[9] << 8) | p[10]);

      int   rssi = LoRa.packetRssi();
      float snr  = LoRa.packetSnr();

      Serial.print(millis());   Serial.print(',');
      Serial.print(seq);        Serial.print(',');
      Serial.print(rssi);       Serial.print(',');
      Serial.print(snr, 2);     Serial.print(',');
      Serial.print(vbat);       Serial.print(',');
      Serial.print(rol);        Serial.print(',');
      Serial.print(pit);        Serial.print(',');
      Serial.print(yaw);        Serial.print(',');
      Serial.println(ok ? 1 : 0);

      if (!ok) n_crc_bad++;
      if (!have_first) { seq_first = seq; have_first = true; }
      seq_last = seq;
      n_rx++; rssi_sum += rssi; snr_sum += snr;
    }
  }

  if (millis() - t_stats >= STATS_MS) {
    if (n_rx > 0) {
      uint32_t expected = (uint32_t)(seq_last - seq_first) + 1;
      float pdr = expected ? (100.0f * n_rx / expected) : 0.0f;
      Serial.print(F("#PDR rx=")); Serial.print(n_rx);
      Serial.print(F(" expected="));  Serial.print(expected);
      Serial.print(F(" pdr="));       Serial.print(pdr, 1);
      Serial.print(F("% mean_rssi=")); Serial.print(rssi_sum / n_rx, 1);
      Serial.print(F(" mean_snr="));   Serial.print(snr_sum / n_rx, 2);
      Serial.print(F(" crc_bad="));    Serial.println(n_crc_bad);
    } else {
      Serial.println(F("#PDR no packets in window"));
    }
    n_rx = 0; n_crc_bad = 0; rssi_sum = 0; snr_sum = 0; have_first = false;
    t_stats = millis();
  }
}
