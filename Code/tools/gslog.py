# =====================================================================
# TEL 599 - outdoor test logger for 07_gs_full_array
# Victor C. Abuka (231398)
#
# Reads the ground station over USB and saves each run straight to a file,
# then checks the run (right mode, no board restart, how many lines missed).
# Close the Arduino Serial Monitor first: only one program can use the port.
#
# Usage (in Command Prompt, inside the folder holding this file):
#   python gslog.py -60      sweep only            -> sweep_-60.txt
#   python gslog.py 0        sweep, fixed 6, adaptive, ML
#                            -> sweep_0.txt, fixed6_0.txt, adapt_0.txt, ml_0.txt
#   python gslog.py leak     30 s sweep with SUM unplugged -> leak_0.txt
# Angles that get all four runs: 0, +22, -45, +45. Others get the sweep only.
# Run only some modes:  python gslog.py 45 adapt ml      (choices: sweep fixed adapt ml)
# Optional: the COM port (default COM6), e.g.  python gslog.py 0 COM7
# =====================================================================

import sys
import time
import serial   # pip install pyserial

BAUD = 115200
FULL_ANGLES = {0, 22, -45, 45}
TITLE = "# TEL599 full-array ground station"


def angle_tag(a):
    return "0" if a == 0 else f"{a:+d}"


class Disconnected(Exception):
    pass


def log_event(text):
    with open("gslog_events.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S") + "  " + text + "\n")


def open_port(port):
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = BAUD
    ser.timeout = 0.2
    ser.dtr = False     # do not reset the board when the port opens
    ser.rts = False
    ser.open()
    return ser


def record(ser, name, cmd, seconds, want_mode):
    """Send cmd, wait for the '# mode:' reply, then save `seconds` of output."""
    fname = name + ".txt"
    print(f"\n=== {fname}: command '{cmd}', {seconds} s ===")
    try:
        ser.reset_input_buffer()
        ser.write((cmd + "\n").encode())
    except (serial.SerialException, OSError):
        raise Disconnected()

    lines = []
    started = False
    t_cmd = time.time()
    t_start = None
    buf = b""
    while True:
        now = time.time()
        if not started and now - t_cmd > 4:
            print("  (no '# mode:' reply seen, recording anyway)")
            started, t_start = True, now
        if started and now - t_start >= seconds:
            break
        try:
            buf += ser.read(ser.in_waiting or 1)
        except (serial.SerialException, OSError):
            raise Disconnected()
        while b"\n" in buf:
            raw, buf = buf.split(b"\n", 1)
            line = raw.decode("utf-8", errors="replace").rstrip("\r")
            if not started:
                if line.startswith("# mode:"):
                    started, t_start = True, time.time()
                else:
                    continue
            lines.append(line)
            left = int(seconds - (time.time() - t_start))
            print(f"  [{left:3d}s left] {line}")

    with open(fname, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return check(fname, lines, want_mode)


def check(fname, lines, want_mode):
    pkts, wrong_mode, crc_bad, resets = [], 0, 0, 0
    last_t = None
    for ln in lines:
        if ln.startswith(TITLE):
            resets += 1
            continue
        parts = ln.split(",")
        if len(parts) != 7:
            continue
        try:
            t_ms, seq, mode, beam, rssi = int(parts[0]), int(parts[1]), parts[2], int(parts[3]), int(parts[4])
        except ValueError:
            continue
        if last_t is not None and t_ms < last_t:
            resets += 1
        last_t = t_ms
        if mode != want_mode:
            wrong_mode += 1
        if parts[6].strip() != "1":
            crc_bad += 1
        pkts.append((seq, beam, rssi))

    missed = 0
    for a, b in zip(pkts, pkts[1:]):
        if b[0] > a[0] + 1:
            missed += b[0] - a[0] - 1
    expected = len(pkts) + missed

    print(f"\n--- check {fname} ---")
    print(f"  packet lines saved : {len(pkts)}")
    print(f"  lines missed       : {missed} of {expected}")
    print(f"  CRC failures       : {crc_bad}")
    print(f"  wrong-mode lines   : {wrong_mode}")
    print(f"  board restarts     : {resets}")

    if want_mode == "sweep" and pkts:
        per = {}
        for _, b, r in pkts:
            per.setdefault(b, []).append(r)
        best = max(per, key=lambda k: sum(per[k]) / len(per[k]))
        txt = "  ".join(f"b{k}:{sum(v)/len(v):.1f}" for k, v in sorted(per.items()))
        print(f"  mean RSSI per beam : {txt}")
        print(f"  strongest beam     : {best}")

    ok = len(pkts) > 0 and resets == 0 and wrong_mode == 0 and (expected == 0 or missed / expected <= 0.10)
    if ok:
        print("  RESULT: OK")
    else:
        print("  RESULT: REDO THIS RUN")
        if len(pkts) == 0:
            print("  reason: no packets. Is the drone on?")
        if resets:
            print("  reason: the ground station restarted during the run.")
        if wrong_mode:
            print("  reason: some lines were in the wrong mode.")
        if expected and missed / expected > 0.10:
            print("  reason: more than 10% of lines missed.")
    return ok


def reconnect(link):
    """The USB link dropped: close, then keep trying to reopen for 60 s."""
    try:
        link["ser"].close()
    except Exception:
        pass
    print("\n!!! USB connection lost. Reconnecting (do not touch anything) !!!")
    t0 = time.time()
    while time.time() - t0 < 60:
        time.sleep(1.0)
        try:
            link["ser"] = open_port(link["port"])
            # make sure the port stays up for 4 s before trusting it
            t_chk = time.time()
            while time.time() - t_chk < 4.0:
                link["ser"].read(link["ser"].in_waiting or 1)
            print(f"Reconnected after {time.time() - t0:.0f} s. Redoing this run from the start.")
            log_event(f"reconnected after {time.time() - t0:.0f} s")
            return
        except (serial.SerialException, OSError):
            try:
                link["ser"].close()
            except Exception:
                pass
    log_event("could not reconnect within 60 s")
    raise SystemExit("Could not reconnect within 60 s. Unplug the USB cable, plug it back in, and run the same command again.")


def run_with_retry(link, name, cmd, seconds, want_mode):
    drops = 0
    while True:
        try:
            ok = record(link["ser"], name, cmd, seconds, want_mode)
        except Disconnected:
            drops += 1
            log_event(f"USB lost during {name} (drop {drops} in a row)")
            reconnect(link)
            if drops >= 3:
                print("\n*** The ground station keeps restarting (3 drops in a row). ***")
                print("Look at the '# up ... last reset:' line above for the reason.")
                print("Check power and wiring as in the chat instructions, then:")
                ans = input("Press Enter to try this run again, or type skip and press Enter to move on: ")
                if ans.strip().lower() == "skip":
                    log_event(f"skipped {name}")
                    return
                drops = 0
            continue
        if ok:
            return
        ans = input("\nRedo this run now? Type y and press Enter to redo, or just press Enter to skip: ")
        if ans.strip().lower() != "y":
            return


def main():
    if len(sys.argv) < 2:
        print("Usage: python gslog.py ANGLE [COMPORT]   e.g.  python gslog.py -45")
        print("       python gslog.py leak [COMPORT]")
        return
    arg = sys.argv[1]
    port = "COM6"
    only = []
    for extra in sys.argv[2:]:
        if extra.upper().startswith("COM"):
            port = extra.upper()
        else:
            only.append(extra.lower())

    link = {"port": port, "ser": open_port(port)}
    time.sleep(2.0)
    print(f"Connected to {port}.")
    try:
        if arg.lower() == "leak":
            input("Unplug the radio cable from the combiner SUM port, then press Enter: ")
            run_with_retry(link, "leak_0", "s", 30, "sweep")
            print("\nPlug the SUM cable back in.")
        else:
            a = int(arg)
            tag = angle_tag(a)
            runs = only or (["sweep", "fixed", "adapt", "ml"] if a in FULL_ANGLES else ["sweep"])
            if "sweep" in runs:
                run_with_retry(link, f"sweep_{tag}", "s", 90, "sweep")
            if "fixed" in runs:
                run_with_retry(link, f"fixed6_{tag}", "b 6", 60, "fixed")
            if "adapt" in runs:
                run_with_retry(link, f"adapt_{tag}", "a", 90, "adapt")
            if "ml" in runs:
                run_with_retry(link, f"ml_{tag}", "m", 90, "ml")
            try:
                link["ser"].write(b"s\n")
            except (serial.SerialException, OSError):
                pass
        print(f"\nDone with {arg}. Files are in this folder.")
    finally:
        try:
            link["ser"].close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
