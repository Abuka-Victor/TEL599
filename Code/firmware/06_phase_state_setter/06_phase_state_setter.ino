// 06_phase_state_setter.ino
// Ground-station ESP32-S3: set each element's 2-bit phase state by hand,
// for VNA measurement of the full 4-channel phase-shifter array.
//
// Wiring (Chapter 3 pin map). Each GPIO drives the CTRL of BOTH switches of one stage.
//   Element 1: A1 = GPIO4   B1 = GPIO5
//   Element 2: A2 = GPIO6   B2 = GPIO7
//   Element 3: A3 = GPIO15  B3 = GPIO16
//   Element 4: A4 = GPIO17  B4 = GPIO18
//   A stage = 0/90 deg (238 mm delay), B stage = 0/180 deg (291 mm delay)
//   CTRL low -> reference path (RF2), CTRL high -> delay path (RF1)
//
// Serial Monitor: 115200 baud, line ending "Newline".
// Commands:
//   3 10     element 3 -> A=1 B=0 (90 deg)
//   all 00   every element -> reference state
//   ?        print the current states

const int PIN_A[4] = {4, 6, 15, 17};
const int PIN_B[4] = {5, 7, 16, 18};
int stA[4] = {0, 0, 0, 0};
int stB[4] = {0, 0, 0, 0};

void applyStates() {
  for (int i = 0; i < 4; i++) {
    digitalWrite(PIN_A[i], stA[i] ? HIGH : LOW);
    digitalWrite(PIN_B[i], stB[i] ? HIGH : LOW);
  }
}

void showStates() {
  Serial.println("# element : A B  nominal phase   (GPIO levels)");
  for (int i = 0; i < 4; i++) {
    int ph = stA[i] * 90 + stB[i] * 180;
    Serial.printf("  E%d : %d %d   %3d deg       (GPIO%d=%d, GPIO%d=%d)\n",
                  i + 1, stA[i], stB[i], ph, PIN_A[i], stA[i], PIN_B[i], stB[i]);
  }
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 4; i++) {
    pinMode(PIN_A[i], OUTPUT);
    pinMode(PIN_B[i], OUTPUT);
  }
  applyStates();
  delay(800);
  Serial.println();
  Serial.println("# Phase state setter (06). Commands:");
  Serial.println("#   <element> <AB>   e.g.  3 10   -> element 3: A=1 B=0 (90 deg)");
  Serial.println("#   all <AB>         e.g.  all 00 -> every element to that state");
  Serial.println("#   ?                show states");
  showStates();
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s.length() == 0) return;
  if (s == "?") { showStates(); return; }

  int sp = s.indexOf(' ');
  if (sp < 0) { Serial.println("! format: <1-4 | all> <00|10|01|11>"); return; }
  String who = s.substring(0, sp);
  String ab = s.substring(sp + 1);
  ab.trim();
  if (ab.length() != 2 || (ab[0] != '0' && ab[0] != '1') || (ab[1] != '0' && ab[1] != '1')) {
    Serial.println("! state must be 00, 10, 01 or 11");
    return;
  }
  int a = ab[0] - '0';
  int b = ab[1] - '0';

  if (who == "all") {
    for (int i = 0; i < 4; i++) { stA[i] = a; stB[i] = b; }
  } else {
    int e = who.toInt();
    if (e < 1 || e > 4) { Serial.println("! element must be 1-4 or all"); return; }
    stA[e - 1] = a;
    stB[e - 1] = b;
  }
  applyStates();
  showStates();
}
