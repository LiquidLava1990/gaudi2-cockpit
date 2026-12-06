# CockPit V12: live dashboard for an 8x Gaudi 2 server

A one-screen terminal dashboard for an 8x Intel Gaudi 2 (HL-225 / HL-2080) box, built to catch **fabric link flaps** while a model is serving, next to temps, power, fans and storage. It redraws every second; slow readers poll in background threads, so a slow `hl-smi` or `ipmitool` call never freezes the screen.

Single Python file, standard library only.

## What it shows

- **Accelerators (8 OAMs):** temperature, power, utilization, HBM fill, hottest HBM, throttle and ECC flags, and a **per-card flap counter**.
- **Fabric:** scale-up and scale-out link state from `hl-smi -n`, SerDes and UBB temperatures, and a **port 9 watch line** (how many cards have port 9 up, total toggles, toggles per second).
- **CPUs:** temperature, live clock and percent busy per socket, plus the PCH.
- **Host:** load average, top process, uptime, last reboot reason, whether a vLLM serve is listening.
- **Power:** node draw with peak and average, per-PSU count, inlet, VRM and DIMM temperatures.
- **Memory and storage:** RAM and swap, NVMe temperature, capacity and wear per drive.
- **Cooling:** CPU, chassis and PSU fan RPM.

Sample output: [sample-output.txt](sample-output.txt). It was taken during a live serve, after the fabric fix: port 9 is 8/8 up with 0 toggles per second.

## How it counts flaps

There is no event log of flaps, so the dashboard reads the hardware's own cumulative counters from `hl-smi -n stats`: `pcs_link_toggles` and `pcs_local_faults` per port.

- **Flaps per card:** the toggle count summed over ports, ignoring tiny benign counts below 1,000.
- **Active flapping:** growth between two polls (shown with an up arrow), converted to flaps per second. A big jump inside one poll window (over 200,000) raises a warning.
- **Port 9 watch:** port 9 is tracked on its own, because on Gaudi 2 it shares a MAC macro with external port 8. If port 8 is uncabled, the driver keeps resetting it, which toggles port 9 and stalls the TP=8 all-reduce. Healthy is "8/8 up, 0/s". The fix for that storm is in [gaudi2-common/fabric-flap-fix](https://github.com/LiquidLava1990/gaudi2-common/tree/fabric-flap-fix/fabric-flap-fix).

The per-card counters take about 20 seconds to read across 8 cards, so the flap column shows "..." for up to 90 seconds after start.

## Requirements

- Linux with the Habana driver and `hl-smi`.
- `lm-sensors` (`sensors -j`) for CPU, PCH and NVMe temperatures.
- `ipmitool` and `nvme-cli`, run through **passwordless sudo** (`sudo -n`), for fans, PSUs, board temperatures and drive wear. Without it those panels stay empty; everything else still works.
- A terminal with 24-bit color and UTF-8 (block and box characters). `--no-color` turns color off.

## Run

```bash
./cockpit-v12                  # live, redraws every second; q or Ctrl-C quits
./cockpit-v12 --interval 2     # slower redraw
./cockpit-v12 --once           # print one frame and exit
```

### Desktop icon (GNOME and others)

```bash
INSTALL_DIR="$PWD"
sed "s#INSTALL_DIR#$INSTALL_DIR#g" cockpit-v12.desktop > ~/.local/share/applications/cockpit-v12.desktop
cp ~/.local/share/applications/cockpit-v12.desktop ~/Desktop/   # optional desktop icon
```

`cockpit-launch` opens the dashboard in Ptyxis, GNOME Terminal, Konsole or xterm, whichever is installed.

## Machine-specific settings

Edit these in `cockpit-v12` for your box:

- `_NVME_ROLES`: maps mount points (`/mnt/fastmodels`, `/mnt/data1`, `/mnt/data2`) to drive labels.
- `FAB_FLAP_FLOOR` and `FAB_ACTIVE_WARN`: the flap noise floor and the per-poll warning threshold.

## Safety

Read-only. It only runs `hl-smi` queries, reads `/proc` and `/sys`, and runs `sensors`, `ipmitool sdr` and `nvme smart-log`. It puts no load on the cards and changes no settings, so it is safe to leave open beside a live serve.

- All command output is cleaned of terminal control characters before it is drawn, so a process name or log line cannot inject escape sequences.
- The BMC sensor cache lives in a private per-user folder (`$XDG_RUNTIME_DIR/cockpit-v12`, or `~/.cache/cockpit-v12`, mode 0700). It is only handed to `sudo ipmitool` when it is a regular file owned by you or root that nobody else can write.

## Tests

On the server (Linux, Python 3.10+):

```bash
python3 -m unittest discover -s tests -v
```
