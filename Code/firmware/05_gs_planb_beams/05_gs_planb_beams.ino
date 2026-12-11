// ===================================================================
// TEL 599  -  Plan B ground station: 4-beam switching + logger
// Victor C. Abuka (231398)
//
// Hardware
//   LoRa module (combiner output -> ANT) : same pins as the logger
//   CTRL_A (GPIO4) -> CTRL of SW1 and SW2  (element 3, 0/90 deg stage)
//   CTRL_B (GPIO5) -> CTRL of SW3 and SW4  (element 4, 0/180 deg stage)
//   All four switches: VDD -> 3V3, GND -> GND, EN -> GND
//
// Beam (state) numbers
//   beam 0 : A=0 B=0      beam 1 : A=1 B=0
//   beam 2 : A=0 B=1      beam 3 : A=1 B=1
//
// Modes (type in the Serial Monitor box, then Enter)
//   s       sweep: next beam after every packet (default)
//   0..3    fixed: hold that beam
//   a       adaptive: try all 4 beams, keep the strongest for 20 packets
//
// Output, one line per packet:
//   t_ms,seq,mode,beam,rssi,snr,crc_ok
// plus a "#BEAMS" summary line every 5 s.
// ===================================================================

#include <SPI.h>
#include <LoRa.h>
#include <math.h>

#define PIN_SCK   12
#define PIN_MISO  13
#define PIN_MOSI  11
#define PIN_CS    10
#define PIN_RST    9
#define PIN_DIO0   8
#define CTRL_A     4
#define CTRL_B     5

#define LORA_FREQ   915E6
#define LORA_SF     7
#define LORA_BW     125E3
#define LORA_CR     5
#define LORA_SYNC   0x34
#define NODE_ID     0xA7

#define STATS_MS      5000
#define TIMEOUT_MS     450   // no packet for this long -> count as lost, move on (sweep)
#define HOLD_PACKETS    20   // adaptive: packets to keep the chosen beam

enum Mode { SWEEP, FIXED, ADAPT };
Mode mode = SWEEP;
int beam = 0;

// adaptive state
int   adaptStep = 0;          // 0..3 sounding, 4 = holding
int   holdLeft  = 0;
float soundRssi[4];

// statistics
uint32_t nRx[4], nLost[4];
float    rssiSum[4];
uint32_t tStats = 0, tLast = 0;
int32_t  lastSeq = -1;

uint8_t crc8(const uint8_t *d, size_t n) {
  uint8_t c = 0x00;
  for (size_t i = 0; i < n; i++) {
    c ^= d[i];
    for (uint8_t b = 0; b < 8; b++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x07) : (uint8_t)(c << 1);
  }
  return c;
}

void setBeam(int b) {
  beam = b & 3;
  digitalWrite(CTRL_A, (beam & 1) ? HIGH : LOW);
  digitalWrite(CTRL_B, (beam & 2) ? HIGH : LOW);
}

const char *modeName() { return mode == SWEEP ? "sweep" : (mode == FIXED ? "fixed" : "adapt"); }

void resetStats() {
  for (int i = 0; i < 4; i++) { nRx[i] = 0; nLost[i] = 0; rssiSum[i] = 0; }
  tStats = millis();
}

void startAdapt() { mode = ADAPT; adaptStep = 0; setBeam(0); }

void handleSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 's') { mode = SWEEP; Serial.println(F("# mode: sweep")); }
    else if (c >= '0' && c <= '3') { mode = FIXED; setBeam(c - '0'); Serial.printf("# mode: fixed beam %d\n", beam); }
    else if (c == 'a') { startAdapt(); Serial.println(F("# mode: adaptive")); }
    else continue;
    resetStats();
  }
}

// called after every received packet (rssi valid) or after a timeout (rssi = NAN)
void nextBeam(float rssi) {
  if (mode == SWEEP) { setBeam(beam + 1); return; }
  if (mode != ADAPT) return;
  if (adaptStep < 4) {
    soundRssi[adaptStep] = isnan(rssi) ? -200 : rssi;
    adaptStep++;
    if (adaptStep < 4) { setBeam(adaptStep); return; }
    int best = 0;
    for (int i = 1; i < 4; i++) if (soundRssi[i] > soundRssi[best]) best = i;
    Serial.printf("#ADAPT sounded %.0f %.0f %.0f %.0f -> beam %d\n",
                  soundRssi[0], soundRssi[1], soundRssi[2], soundRssi[3], best);
    setBeam(best);
    holdLeft = HOLD_PACKETS;
    return;
  }
  if (--holdLeft <= 0) { adaptStep = 0; setBeam(0); }
}

void setup() {
  Serial.begin(115200);
  pinMode(CTRL_A, OUTPUT);
  pinMode(CTRL_B, OUTPUT);
  setBeam(0);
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

  Serial.println(F("# TEL599 Plan B ground station (4 beams)"));
  Serial.println(F("# commands: s = sweep, 0-3 = fixed beam, a = adaptive"));
  Serial.println(F("t_ms,seq,mode,beam,rssi,snr,crc_ok"));
  resetStats();
  tLast = millis();
}

void loop() {
  handleSerial();

  int sz = LoRa.parsePacket();
  if (sz == 13) {
    uint8_t p[13];
    for (int i = 0; i < 13; i++) p[i] = LoRa.read();
    if (p[0] == NODE_ID) {
      bool ok = (crc8(p, 12) == p[12]);
      uint16_t seq = ((uint16_t)p[1] << 8) | p[2];
      int   rssi = LoRa.packetRssi();
      float snr  = LoRa.packetSnr();
      int   usedBeam = beam;

      if (lastSeq >= 0) {
        int gap = (int)(uint16_t)(seq - (uint16_t)lastSeq) - 1;
        if (gap > 0 && gap < 50) nLost[usedBeam] += gap;
      }
      lastSeq = seq;

      Serial.printf("%lu,%u,%s,%d,%d,%.2f,%d\n", (unsigned long)millis(), seq, modeName(),
                    usedBeam, rssi, snr, ok ? 1 : 0);
      if (ok) { nRx[usedBeam]++; rssiSum[usedBeam] += rssi; }
      tLast = millis();
      nextBeam(ok ? (float)rssi : NAN);
    }
  } else if (millis() - tLast > TIMEOUT_MS) {      // nothing heard on this beam
    tLast = millis();
    if (mode != FIXED) nextBeam(NAN);
  }

  if (millis() - tStats >= STATS_MS) {
    Serial.print(F("#BEAMS mode=")); Serial.print(modeName());
    for (int i = 0; i < 4; i++) {
      Serial.printf(" | b%d rx=%lu lost=%lu rssi=", i, (unsigned long)nRx[i], (unsigned long)nLost[i]);
      if (nRx[i]) Serial.print(rssiSum[i] / nRx[i], 1); else Serial.print(F("-"));
    }
    Serial.println();
    resetStats();
  }
}
