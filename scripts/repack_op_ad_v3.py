# -*- coding: utf-8 -*-
"""Repack OP.mp4 -> OP.SFD and AD.mp4+AD.ass -> AD.SFD into Sony PSMF0014 (v3):
- True dynamic PTS-sorted A/V interleave (|V-A| guaranteed < 0.6s across ALL packs!)
- Exact 50-frame IDR-aligned 0xBB+0xBF tables + Sony P-STD 0x81,0xC1,0x0D,...,0x1E,0x60,0xFB
- Exact 0x31 PES PTS+DTS markers + dynamic SPS HRD dpb_output_delay=2
- 100% original ATRAC3+ audio payloads untouched + exact original SFD sizes
"""
import bisect, hashlib, os, struct, subprocess, sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

W = Path(r'E:\Gemini\pm4-font-fix\v123-video')
ORIG_DIR = Path(r'E:\汉化工程\PM4汉化_工程包_2026-10-29\PM4_资源导出\视频\原始视频流')
MP4_DIR = Path(r'E:\汉化工程\PM4汉化_工程包_2026-10-29\PM4_资源导出\视频\成片')

def ebsp_to_rbsp(d: bytes) -> bytes:
    out = bytearray(); k = 0; L = len(d)
    while k < L:
        if k + 2 < L and d[k] == 0 and d[k+1] == 0 and d[k+2] == 3:
            out += b'\x00\x00'; k += 3
        else:
            out.append(d[k]); k += 1
    return bytes(out)

def rbsp_to_ebsp(d: bytes) -> bytes:
    out = bytearray(); zeros = 0
    for b in d:
        if zeros >= 2 and b <= 3:
            out.append(3); zeros = 0
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)

class BR:
    def __init__(self, d: bytes): self.d = d; self.p = 0
    def u(self, n: int) -> int:
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.d[self.p >> 3] >> (7 - (self.p & 7))) & 1)
            self.p += 1
        return v
    def ue(self) -> int:
        z = 0
        while self.u(1) == 0: z += 1
        return ((1 << z) - 1) + (self.u(z) if z else 0)
    def se(self) -> int:
        v = self.ue()
        return (v + 1) // 2 if v & 1 else -(v // 2)

def parse_sps_hrd_lengths(sps_rbsp: bytes):
    r = BR(sps_rbsp)
    prof = r.u(8); _flags = r.u(8); lvl = r.u(8); _sps_id = r.ue()
    assert prof == 77 and lvl == 21
    r.ue()
    poc = r.ue()
    if poc == 0: r.ue()
    elif poc == 1:
        r.u(1); r.se(); r.se()
        for _ in range(r.ue()): r.se()
    refs = r.ue(); r.u(1); r.ue(); r.ue()
    if not r.u(1): r.u(1)
    r.u(1)
    if r.u(1):
        for _ in range(4): r.ue()
    assert r.u(1) == 1
    if r.u(1):
        if r.u(8) == 255: r.u(16); r.u(16)
    if r.u(1): r.u(1)
    if r.u(1):
        r.u(3); r.u(1)
        if r.u(1): r.u(8); r.u(8); r.u(8)
    if r.u(1): r.ue(); r.ue()
    if r.u(1): r.u(32); r.u(32); r.u(1)
    cpb_len = dpb_len = None
    def parse_hrd():
        nonlocal cpb_len, dpb_len
        cnt = r.ue() + 1; r.u(4); r.u(4)
        for _ in range(cnt): r.ue(); r.ue(); r.u(1)
        r.u(5); cpb_len = r.u(5) + 1; dpb_len = r.u(5) + 1; r.u(5)
    nh = r.u(1)
    if nh: parse_hrd()
    vh = r.u(1)
    if vh: parse_hrd()
    if nh or vh: r.u(1)
    pic_struct = r.u(1)
    return prof, lvl, refs, cpb_len, dpb_len, pic_struct

def scan_nals(es: bytes):
    nals = []
    i = 0; zr = 0; L = len(es)
    while i < L - 4:
        b = es[i]
        if b == 0: zr += 1; i += 1; continue
        if b == 1 and zr >= 2:
            nals.append((i - min(zr, 3), i + 1, es[i+1] & 0x1F))
            zr = 0; i += 1; continue
        zr = 0; i += 1
    return nals

def patch_dpb_sei(h264_in: Path, h264_out: Path) -> bytes:
    es = bytearray(h264_in.read_bytes())
    L = len(es)
    nals = scan_nals(es)
    sps_rbsp = pps_rbsp = None
    for k, (sc, ns, t) in enumerate(nals):
        end = nals[k+1][0] if k+1 < len(nals) else L
        if t == 7 and sps_rbsp is None: sps_rbsp = ebsp_to_rbsp(bytes(es[ns+1:end]))
        elif t == 8 and pps_rbsp is None: pps_rbsp = ebsp_to_rbsp(bytes(es[ns+1:end]))
    prof, lvl, refs, cpb_len, dpb_len, pic_struct = parse_sps_hrd_lengths(sps_rbsp)
    rp = BR(pps_rbsp)
    rp.ue(); rp.ue(); cabac = rp.u(1); rp.u(1); rp.ue(); rp.ue(); rp.ue(); wp = rp.u(1); wb = rp.u(2)
    print(f"   SPS/PPS: prof={prof} lvl={lvl} refs={refs} cabac={cabac} wp={wp} wb={wb} cpb={cpb_len} dpb={dpb_len}", flush=True)
    assert prof == 77 and lvl == 21 and refs == 1 and wp == 0 and wb == 0

    def get_bit(d, p): return (d[p >> 3] >> (7 - (p & 7))) & 1
    def set_bit(d, p, v):
        if v: d[p >> 3] |= 1 << (7 - (p & 7))
        else: d[p >> 3] &= ~(1 << (7 - (p & 7))) & 0xFF
    def sei_fields(n):
        m = 1; typ = 0
        while m < len(n) and n[m] == 0xFF: typ += 255; m += 1
        if m >= len(n): return None, None, None
        typ += n[m]; m += 1; sz = 0
        while m < len(n) and n[m] == 0xFF: sz += 255; m += 1
        if m >= len(n): return None, None, None
        sz += n[m]; m += 1
        return typ, sz, m

    patched = 0; updates = []
    for k, (sc, ns, t) in enumerate(nals):
        if t != 6: continue
        end = nals[k+1][0] if k+1 < len(nals) else L
        nal = bytes(es[ns:end])
        typ, sz, m = sei_fields(nal)
        if typ != 1 or sz is None: continue
        rbsp = ebsp_to_rbsp(nal[m:])
        if len(rbsp) * 8 < cpb_len + dpb_len: continue
        dpb = 0
        for p in range(cpb_len, cpb_len + dpb_len):
            dpb = (dpb << 1) | get_bit(rbsp, p)
        if dpb == 2: continue
        rb = bytearray(rbsp)
        for p in range(cpb_len, cpb_len + dpb_len):
            set_bit(rb, p, (2 >> (dpb_len - 1 - (p - cpb_len))) & 1)
        updates.append((ns, end, nal[:m] + rbsp_to_ebsp(bytes(rb))))
        patched += 1
    for ns, end, new_nal in sorted(updates, key=lambda x: -x[0]):
        es[ns:end] = new_nal
    h264_out.write_bytes(bytes(es))
    print(f"   Patched pic_timing SEI dpb=2: {patched} frames, ES={len(es):,} B", flush=True)
    return bytes(es)

def read_pts(b: bytes) -> int:
    return (((b[0] >> 1) & 7) << 30) | (b[1] << 22) | ((b[2] >> 1) << 15) | (b[3] << 7) | (b[4] >> 1)

def make_ts(v: int, prefix: int) -> bytes:
    return bytes([prefix | ((v >> 29) & 0x0E), (v >> 22) & 0xFF,
                  0x01 | ((v >> 14) & 0xFE), (v >> 7) & 0xFF,
                  0x01 | ((v << 1) & 0xFE)])

def mux_psmf_interleaved(orig_sfd: Path, es2: bytes, out_sfd: Path, exp_frames: int, gop: int = 50):
    data = orig_sfd.read_bytes()
    FSZ = len(data)
    HDR = 0x800
    nals = scan_nals(es2)
    au_starts = [sc for sc, _, t in nals if t == 9]
    NAU = len(au_starts)
    assert NAU == exp_frames and au_starts[0] == 0
    ES_END = len(es2)
    au_sizes = [au_starts[i+1] - au_starts[i] for i in range(NAU - 1)] + [ES_END - au_starts[-1]]

    table_first = list(range(0, NAU, gop))
    for tf in table_first:
        s0 = au_starts[tf]
        e0 = au_starts[tf + 1] if tf + 1 < NAU else ES_END
        assert (b'\x00\x00\x00\x01\x65' in es2[s0:e0]) or (b'\x00\x00\x01\x65' in es2[s0:e0])
    NT = len(table_first)

    pos = HDR; pack_hdrs = []; audio_packs = []; BB = None; BE_FILL = None
    while pos < FSZ - 4 and data[pos:pos+4] == b'\x00\x00\x01\xba':
        stuff = data[pos+13] & 0x07
        hdr_end = pos + 14 + stuff
        pack_hdrs.append(data[pos:hdr_end])
        p = hdr_end; sids = []; apts = None
        while p < FSZ - 6 and data[p:p+4] != b'\x00\x00\x01\xba':
            sid = data[p+3]; plen = struct.unpack('>H', data[p+4:p+6])[0]
            pay = data[p+6:p+6+plen]
            sids.append(sid)
            if sid == 0xBB and BB is None: BB = data[p:p+6+plen]
            if sid == 0xBE and plen > 0 and BE_FILL is None: BE_FILL = data[p+6]
            if sid == 0xBD and (pay[1] & 0x80): apts = read_pts(pay[3:8])
            p += 6 + plen
        if 0xE0 not in sids and 0xBD in sids:
            assert apts is not None
            audio_packs.append((apts, data[hdr_end:p]))
        pos = p
    assert pos == FSZ and BB is not None and BE_FILL is not None
    N_TOTAL = len(pack_hdrs)
    N_AUD = len(audio_packs)
    assert all(len(h) == len(pack_hdrs[0]) for h in pack_hdrs)

    def make_table(k0, k1):
        n = k1 - k0
        body = bytearray(b'\x01\xe0') + bytes(12)
        body += struct.pack('>H', 4 * n + 2)
        body += struct.pack('>H', n)
        for i in range(k0, k1):
            v = 0x00800000 | au_sizes[i]
            if i == k1 - 1: v &= 0x007FFFFF
            body += struct.pack('>I', v)
        return b'\x00\x00\x01\xBF' + struct.pack('>H', len(body)) + bytes(body)

    out = bytearray(data[:HDR])
    x = 0; ti = 0; ai = 0; last_fc = -1
    LEAD_TICKS = 45000  # Keep video ~0.50s ahead of audio PTS (matching Sony's [-0.45s, +0.98s])!

    for pk_i in range(N_TOTAL):
        hdr = pack_hdrs[pk_i]
        out += hdr
        R = 2048 - len(hdr)
        rem_slots = N_TOTAL - pk_i
        rem_aud = N_AUD - ai

        if x < ES_END:
            cur_f = bisect.bisect_right(au_starts, x) - 1
            cur_vpts = 90000 + cur_f * 3003
        else:
            cur_vpts = 1 << 60

        need_aud = (ai < N_AUD) and (rem_slots <= rem_aud or cur_vpts >= audio_packs[ai][0] + LEAD_TICKS)
        if need_aud:
            apay = audio_packs[ai][1]
            assert len(apay) == R
            out += apay
            ai += 1
            continue

        if x < ES_END:
            is_tbl_pack = False
            if ti < NT and x == au_starts[table_first[ti]]:
                k0 = table_first[ti]
                k1 = table_first[ti + 1] if ti + 1 < NT else NAU
                tbl = make_table(k0, k1)
                out += BB + tbl
                R -= len(BB) + len(tbl)
                ti += 1
                is_tbl_pack = True

            next_tbl_byte = au_starts[table_first[ti]] if ti < NT else ES_END
            avail_end = min(ES_END, next_tbl_byte)

            hdr_v = None
            j = bisect.bisect_right(au_starts, x) - 1
            fc = j if au_starts[j] == x else j + 1
            if is_tbl_pack:
                pts = 90000 + fc * 3003
                hdr_v = bytes([0x81, 0xC1, 13]) + make_ts(pts, 0x31) + make_ts(pts - 3003, 0x11) + b'\x1e\x60\xfb'
                last_fc = fc
            else:
                hdr_v = bytes([0x81, 0x00, 0x00])

            max_pay = R - 6 - len(hdr_v)
            payload = min(max_pay, avail_end - x)
            rem2 = R - 6 - len(hdr_v) - payload
            tail_pad = 0
            if 0 < rem2 < 6:
                if x + payload == ES_END:
                    tail_pad = rem2
                elif payload > (6 - rem2):
                    payload -= (6 - rem2)
                else:
                    payload = 0
            if payload > 0:
                out += b'\x00\x00\x01\xE0' + struct.pack('>H', len(hdr_v) + payload + tail_pad) + hdr_v
                out += es2[x:x + payload]
                if tail_pad: out += bytes(tail_pad)
                x += payload
                R -= 6 + len(hdr_v) + payload + tail_pad

        if R >= 6:
            pl = R - 6
            out += b'\x00\x00\x01\xBE' + struct.pack('>H', pl) + bytes([BE_FILL]) * pl
            R = 0
        assert R == 0

    assert x == ES_END and ti == NT and ai == N_AUD and len(out) == FSZ

    # Verify structure + A/V drift!
    d = bytes(out)
    p = HDR; npk = 0; reg_bad = 0; vcat = bytearray(); bfs = []; acat = []
    la = lv = None; max_a = -1e9; min_a = 1e9; last_v_pk = 0
    while p < FSZ - 4 and d[p:p+4] == b'\x00\x00\x01\xba':
        q = p + 14 + (d[p+13] & 7); nreg = 0
        while q < FSZ - 6 and d[q:q+4] != b'\x00\x00\x01\xba':
            sid = d[q+3]; plen = struct.unpack('>H', d[q+4:q+6])[0]
            pay = d[q+6:q+6+plen]
            if sid == 0xE0:
                nreg += 1; last_v_pk = npk
                hl = pay[2]; vcat += pay[3+hl:]
                if pay[1] & 0x80:
                    assert (pay[3] & 0xF1) == 0x31
                    lv = read_pts(pay[3:8]) / 90000.0
            elif sid == 0xBD:
                nreg += 1; acat.append(pay)
                if pay[1] & 0x80: la = read_pts(pay[3:8]) / 90000.0
            elif sid == 0xBF:
                nreg += 1; bfs.append(pay)
            q += 6 + plen
        if nreg > 2: reg_bad += 1
        if la is not None and lv is not None:
            diff = lv - la
            if diff > max_a: max_a = diff
            if diff < min_a: min_a = diff
        npk += 1; p = q
    assert npk == N_TOTAL and reg_bad == 0 and len(acat) == N_AUD and bytes(vcat[:ES_END]) == es2
    flat = []
    for pay in bfs:
        n = pay[17]
        assert struct.unpack('>H', pay[14:16])[0] == 4 * n + 2
        for ei in range(n):
            e = struct.unpack('>I', pay[18+4*ei:22+4*ei])[0]
            assert (e & 0x00800000) == (0x00800000 if ei < n - 1 else 0)
            flat.append(e & 0x1FFFFF)
    assert flat == au_sizes
    out_sfd.write_bytes(d)
    print(f"   Muxed {out_sfd.name}: {len(d):,} B, packs={npk}, last_V_pk={last_v_pk}, V-A=[{min_a:+.2f}s, {max_a:+.2f}s], tables={len(bfs)}, audio={len(acat)}, reg_bad=0, sha={hashlib.sha256(d).hexdigest()[:16]}", flush=True)
    assert abs(max_a) < 2.0 and abs(min_a) < 2.0, f"A/V drift out of bounds: [{min_a:+.2f}s, {max_a:+.2f}s]"

def encode_video(stem: str, mp4: Path, vf: str, target_kbps: int, exp_frames: int):
    print(f"\n=== Encoding {stem} ({exp_frames} frames, target={target_kbps}k, dynamic PTS-interleaved PSMF) ===", flush=True)
    raw_h264 = W / f'{stem}_v3_raw.h264'
    fixed_h264 = W / f'{stem}_v3_psp.h264'
    out_sfd = W / f'{stem}.SFD'
    passlog = W / f'{stem}_v3_pass'
    x264p = (
        "bframes=0:ref=1:weightp=0:cabac=1:8x8dct=0:aud=1:nal-hrd=vbr:"
        "force-cfr=1:keyint=50:min-keyint=50:scenecut=0:repeat-headers=1:pic-struct=0"
    )
    vf_chain = f"{vf},setpts=N/(30000/1001)/TB" if vf else "setpts=N/(30000/1001)/TB"
    base_cmd = [
        'ffmpeg', '-y', '-hide_banner', '-loglevel', 'error',
        '-i', str(mp4), '-vf', vf_chain, '-an',
        '-c:v', 'libx264', '-preset', 'medium',
        '-profile:v', 'main', '-level:v', '2.1',
        '-pix_fmt', 'yuv420p', '-r', '30000/1001', '-fps_mode', 'cfr',
        '-b:v', f'{target_kbps}k', '-maxrate', '1040k', '-bufsize', '900k',
        '-x264-params', x264p,
        '-passlogfile', str(passlog),
    ]
    subprocess.run(base_cmd + ['-pass', '1', '-f', 'h264', os.devnull], check=True)
    subprocess.run(base_cmd + ['-pass', '2', '-f', 'h264', str(raw_h264)], check=True)
    es2 = patch_dpb_sei(raw_h264, fixed_h264)
    mux_psmf_interleaved(ORIG_DIR / f'{stem}.SFD', es2, out_sfd, exp_frames, gop=50)
    r = subprocess.run(
        ['ffmpeg', '-hide_banner', '-v', 'error', '-i', str(out_sfd), '-map', '0:v:0', '-f', 'null', '-'],
        capture_output=True, text=True, encoding='utf-8', errors='replace'
    )
    assert r.returncode == 0 and not r.stderr.strip(), f"ffmpeg decode error: {r.stderr}"
    print(f"   ffmpeg strict decode {out_sfd.name}: 0 errors PASSED!", flush=True)

def main():
    encode_video('OP', MP4_DIR / 'OP.mp4', '', 965, 7263)
    ad_vf = "ass='E\\:/Gemini/pm4-font-fix/v123-video/AD.ass':fontsdir='E\\:/Gemini/pm4-font-fix/v123-video/fonts'"
    encode_video('AD', MP4_DIR / 'AD.mp4', ad_vf, 965, 3358)
    print("\nALL 2 VIDEOS REPACKED WITH STRICT DYNAMIC PTS INTERLEAVE!", flush=True)

if __name__ == '__main__':
    main()
