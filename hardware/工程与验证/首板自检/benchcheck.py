"""Read-only checks for LittlePaw A2.5 first-article evidence. No hardware access."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from decimal import Decimal, InvalidOperation
from collections import defaultdict

IMAGE = Path(__file__).resolve().with_name("LP-A25-LIGHT-0x0.bin")
SIZE = 256784
SHA256 = "4112f5c4649a44fd2cbfbe289fd323cd4574187a8d357d49a1b412fbc461110b"
CONSOLE = re.compile(r"LP-A2\.5 flash=(\d{1,10}) id=([0-9a-fA-F]{6}) sample_psram=([01]) "
                     r"ack20=([01]) rtc51=([01]) ack18=([01]) ack40=([01]) result=([0-9a-fA-F]{2})")
STEPS = ("U9", "U19", "U14", "U13", "U12", "U11", "U10", "red", "green", "blue", "rainbow", "diagnostic")

def require(condition, why):
    if not condition:
        raise ValueError(why)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def local(path, limit):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= limit, "输入非普通文件或超出大小限制")
    with path.open("rb") as fp:
        data = fp.read(limit + 1)
    require(0 < len(data) <= limit, "文件为空或太大")
    return data

def readback(data):
    reference = local(IMAGE, SIZE)
    require(len(reference) == SIZE and digest(reference) == SHA256, "配套工装镜像不匹配")
    require(len(data) == SIZE, "回读范围应为 0x000000 至 0x03EB0F，共 256784 字节")
    if reference != data:
        dif = [i for i, (a, b) in enumerate(zip(data, reference)) if a != b]
        raise ValueError(f"回读有 {len(dif)} 个不同字节，首处在 0x{dif[0]:06X}")
    return {"bytes_equal": SIZE, "range": "0x000000..0x03EB0F", "sha256": SHA256,
            "scope": "只比较所给回读区数据。记录仪器、地址和样板号，另核数据来源。"}

def serial(data, flashid):
    require(re.fullmatch(r"[0-9a-fA-F]{6}", flashid) and int(flashid,16)==0xef4018, "按核准料输入 6 位十六进制 JEDEC ID")
    # Input should be the unedited app console stream for this boot, not a screenshot or a reformatted log.
    text = data.decode("utf-8-sig", errors="replace")
    rounds = 0
    for n, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"\x1b\[[0-9;]*m", "", raw).strip()
        require(not re.search(r"brownout|Guru Meditation|abort\(\)|panic'ed|watchdog.*triggered|assert failed|invalid header|flash read err",line,re.I), f"日志第 {n} 行有故障提示")
        if rounds and re.search(r"ESP-ROM:|rst:0x|Rebooting|boot:0x", line, re.I):
            raise ValueError(f"日志第 {n} 行可能包含意外重启，请逐次分开核查")
        if "LP-A2" not in line:
            continue
        m = CONSOLE.fullmatch(line)
        require(m is not None, f"第 {n} 行格式、版本或长度不符")
        size, fid, *results, flags = m.groups()
        require(int(size) == 16777216 and fid.lower() == flashid.lower(), f"第 {n} 行容量或 JEDEC ID 不符")
        expected = 1 + sum(int(r) << i for i,r in enumerate(results,1))
        require(int(flags,16) == expected, f"第 {n} 行结果位和分项不匹配")
        bad = [k for k,s in zip(("PSRAM","U15","U5","U6","U8"),results) if s!="1"]
        require(expected == 63, f"第 {n} 行诊断异常，检查 "+", ".join(bad))
        rounds += 1
    require(rounds >= 2,"一次冷启动至少保留两个完整 LP-A2.5 结果行")
    return {"matching_result_lines":rounds, "approved_jedec_hex":flashid.upper(), "all_results_hex":"3F",
            "scope":"仅核对本次输入中的诊断行。不能推断物理断电、完整存储、声音或视觉效果。"}

def ps(value, factor):
    # Reject non-finite values and unintended float rounding. All durations use integral picoseconds.
    value = value.strip()
    require(len(value) <= 32 and re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d{1,2})?", value), "时标非有限十进制数")
    a = Decimal(value) * factor
    require(a == a.to_integral_value() and abs(a) < 10**20, "时标精度到 1 ps，注意秒与纳秒")
    return int(a)

def expected_frames():
    ramp = [(12,0,0),(12,4,0),(10,9,0),(0,12,0),(0,8,9),(0,0,12),(8,0,10)]
    rgb = [[(8,8,8) if i==j else (0,0,0) for i in range(7)] for j in range(7)]
    rgb.extend([[c]*7 for c in [(12,0,0),(0,12,0),(0,0,12)]])
    rgb.extend([ramp,[(0,12,0)]*7])
    return [bytes(v for r,g,b in f for v in (g,r,b)) for f in rgb]

def timing(data, error_ns, base_ppm):
    # Compressed single-channel transition export with absolute time and logic level AFTER each edge.
    uncertainty = ps(error_ns, 1000)
    ppm = ps(base_ppm, 1000)  # parts per 10^9
    require(0 < uncertainty <= 200000 and 0 < ppm < 10000000, "请填实际脉宽绝对不确定度（ns）和时基误差界限（ppm），均应为正数")
    def uncertainty_ps(v):
        return uncertainty + (v*ppm+999999999)//1000000000
    records = csv.reader(io.StringIO(data.decode("utf-8-sig")),strict=True)
    header = [a.strip().lower() for a in next(records, [])]
    require(len(header)==2 and header[0] in ("time_s","time_ns","time [s]","time [ns]"), "文件头需为 time_s,level 或 time_ns,level，限单通道边沿")
    factor = 10**3 if "ns" in header[0] else 10**12
    times=[]
    last = None
    for no,row in enumerate(records,2):
        require(len(row)==2 and row[1].strip() in ("0","1"),f"第 {no} 行仅允许一个时标和 0/1 电平")
        t = ps(row[0],factor)
        require(last is None or t > last, f"第 {no} 行时标未递增")
        last=t
        high=row[1].strip()=="1"
        if no == 2 and not high:
            continue  # optional initial idle-low sample
        require(high == (len(times)%2==0), f"第 {no} 行边沿未交替。请提供连续跳变记录，不是逐点采样值")
        times.append(t)
        require(len(times) <= 67201, "最多保留 200 帧")
    require(len(times) >= (24*336+1) and len(times)%336==1, "保留至少两轮，每帧 168 位，最后保留下一帧的首个上升沿")
    count=(len(times)-1)//336
    measures=defaultdict(list)
    frames=[]
    for i in range(count):
        val = 0
        for k in range(168):
            offset = i*336+2*k
            start, falling, end = times[offset:offset+3]
            where = f"帧 {i+1} 第 {k+1} 位 "
            h,l=falling-start, end-falling
            bit=int(h>=480000)
            def band(key,d,lo,hi=None):
                e=uncertainty_ps(d)
                require(d-e>=lo*1000 and (hi is None or d+e<=hi*1000),where+key+f" 为 {d/1000:.3f} ns，含不确定度后无法确认")
                measures[key].append(d)
            band("T1H" if bit else "T0H",h,580 if bit else 220,1000 if bit else 380)
            if k<167:
                band("T1L" if bit else "T0L",l,580,1000)
                band("bit",h+l,1250)
            else:
                # Low after last bit and latch gap are physically indistinguishable on DI.
                require(l-uncertainty_ps(l)-1000000 > 280000000,where+"扣除末位 1000 ns 及不确定度后，复位低电平未证实大于 280 µs")
                measures["last_low_with_gap"].append(l)
            val=(val<<1)|bit
        frames.append(val.to_bytes(21,"big"))
    prefix = int(frames[0] == bytes(21))
    require(count-prefix>=24 and (count-prefix)%12==0, "只接受可选上电全灭帧及至少两轮完整灯序")
    template = expected_frames()
    for i,fr in enumerate(frames[prefix:]):
        k=i%12
        require(fr==template[k],f"帧 {i+1+prefix} 与 {STEPS[k]} 对应的 GRB 字节不符，检查漏脉冲、诊断结果或采集范围")
        # Timing between frame starts is a screen for a truncated or repeated sequence, not an oscillator test.
        delay=(400,)*7+(1000,)*3+(3220,6000)
        start=(i+prefix)*336
        period=times[start+336]-times[start]
        require(Decimal("0.9")*delay[k]*10**9 <= period <= Decimal("1.25")*delay[k]*10**9,
                f"帧 {i+1+prefix} 停留时间明显偏离工装，核对重启或采集时基")
    require(all(k in measures for k in ["T0H","T0L","T1H","T1L","bit","last_low_with_gap"]), "未覆盖全部高低脉宽")
    return {"complete_cycles":(count-prefix)//12,"initial_blank":bool(prefix),"frames":count,
            "decoded_bits":168*count,"independently_observable_periods":167*count,
            "interval_error_ns_before_clock_term":uncertainty/1000,"clock_ppm":ppm/1000,
            "timings_ns":{k:{"n":len(r),"min":min(r)/1000,"max":max(r)/1000} for k,r in sorted(measures.items())},
            "scope":"仅核首灯输入端 GRB 记录。末位低电平与复位相连，无法分别量出末位低宽与完整周期。需另看模拟幅值、上升沿、电源和实灯。"}

def main():
    parser=argparse.ArgumentParser(description="小爪 A2.5 工位文件核对，无硬件操作，不会自动放行")
    sub=parser.add_subparsers(dest="mode",required=True)
    for action in ("readback","serial","timing"):
        p=sub.add_parser(action)
        p.add_argument("path",type=Path)
        if action=="serial":
            p.add_argument("--jedec",required=True,help="工程确认的 6 位十六进制 ID")
        if action=="timing":
            p.add_argument("--error-ns",required=True,help="时间间隔绝对误差上限，ns")
            p.add_argument("--clock-ppm",required=True,help="采集时基误差上限，ppm")
    args=parser.parse_args()
    try:
        data=local(args.path, {"readback":SIZE,"serial":1048576,"timing":4194304}[args.mode])
        if args.mode=="readback":
            require(not args.path.samefile(IMAGE), "不要把工装源文件自身作为读回文件")
            result=readback(data)
        elif args.mode=="serial":
            result=serial(data,args.jedec)
        else:
            result=timing(data,args.error_ns,args.clock_ppm)
        print(json.dumps({"file_check":"MATCH","mode":args.mode,"input_sha256":digest(data),**result},ensure_ascii=False,indent=2))
        return 0
    except (OSError,ValueError,InvalidOperation,csv.Error) as e:
        print("HOLD　"+str(e),file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())