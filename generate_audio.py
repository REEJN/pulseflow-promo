import json
import os
import subprocess
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

OUT_DIR = "/home/antigravity/pulseflow-promo"
AUDIO_DIR = os.path.join(OUT_DIR, "audio_parts")
os.makedirs(AUDIO_DIR, exist_ok=True)

SR = 44100
DURATION = 30.0
TOTAL_SAMPLES = int(SR * DURATION)

VOICE = "fil-PH-BlessicaNeural"
BEATS = [
    {
        "id": "chaos",
        "target_start": 0.45,
        "rate": "+6%",
        "text": "Pagod ka na ba sa magulong spreadsheets, endless tabs, at late na reports?",
    },
    {
        "id": "reveal",
        "target_start": 5.55,
        "rate": "+4%",
        "text": "Meet PulseFlow — ang all-in-one workspace para sa startup mo.",
    },
    {
        "id": "sync",
        "target_start": 10.65,
        "rate": "+6%",
        "text": "Real-time lahat ng metrics mo. Isang click lang, instant sync ang revenue, payouts, at buong team.",
    },
    {
        "id": "ecosystem",
        "target_start": 18.00,
        "rate": "+6%",
        "text": "Kita mo agad ang cashflow at runway — sa desktop man o mobile, super smooth at zero hassle.",
    },
    {
        "id": "outro",
        "target_start": 24.75,
        "rate": "+2%",
        "text": "Level up your startup today. PulseFlow — work smarter, scale faster.",
    },
]


def run_cmd(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def load_wav_mono(path):
    sr, data = wavfile.read(path)
    if data.dtype == np.int16:
        data = data.astype(np.float32) / 32768.0
    elif data.dtype == np.int32:
        data = data.astype(np.float32) / 2147483648.0
    else:
        data = data.astype(np.float32)
    if data.ndim > 1:
        data = data.mean(axis=1)
    assert sr == SR, f"Expected {SR}, got {sr}"
    return data


def trim_silence(x, thresh=0.008, pad_sec=0.03):
    idx = np.where(np.abs(x) > thresh)[0]
    if len(idx) == 0:
        return x
    pad = int(SR * pad_sec)
    a = max(0, idx[0] - pad)
    b = min(len(x), idx[-1] + pad)
    return x[a:b]


def lowpass(x, cutoff, order=3):
    sos = butter(order, min(cutoff / (SR / 2), 0.99), btype="low", output="sos")
    return sosfilt(sos, x, axis=0)


def highpass(x, cutoff, order=2):
    sos = butter(order, max(cutoff / (SR / 2), 0.001), btype="high", output="sos")
    return sosfilt(sos, x, axis=0)


def bandpass(x, low, high, order=2):
    sos = butter(order, [max(low / (SR / 2), 0.001), min(high / (SR / 2), 0.99)], btype="band", output="sos")
    return sosfilt(sos, x, axis=0)


def add_stereo(buf, start_sec, clip, gain=1.0, pan=0.0):
    """Add mono or stereo clip into stereo buffer buf at start_sec."""
    s = int(start_sec * SR)
    if s >= len(buf):
        return
    if clip.ndim == 1:
        angle = (pan + 1.0) * 0.25 * np.pi
        l_g, r_g = np.cos(angle) * gain, np.sin(angle) * gain
        clip_st = np.stack([clip * l_g, clip * r_g], axis=1)
    else:
        clip_st = clip * gain
    e = min(len(buf), s + len(clip_st))
    if e > s:
        buf[s:e] += clip_st[: e - s]


def synth_note(freq, dur, detune=0.003, bright=1400):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Lush dual-detuned pad voice (warm triangle + sine + subtle soft saw)
    f1, f2 = freq * (1 - detune), freq * (1 + detune)
    s_l = 0.45 * np.sin(2 * np.pi * f1 * t) + 0.25 * np.sin(2 * np.pi * freq * t) + 0.18 * np.sin(2 * np.pi * 2 * f1 * t)
    s_r = 0.45 * np.sin(2 * np.pi * f2 * t) + 0.25 * np.sin(2 * np.pi * freq * t) + 0.18 * np.sin(2 * np.pi * 2 * f2 * t)
    # Soft saw shimmer
    saw_l = 0.12 * (2 * ((f1 * t) % 1.0) - 1.0)
    saw_r = 0.12 * (2 * ((f2 * t) % 1.0) - 1.0)
    st = np.stack([s_l + saw_l, s_r + saw_r], axis=1)
    st = lowpass(st, bright, order=3)
    # Smooth envelope
    atk = min(int(0.45 * SR), len(t) // 3)
    rel = min(int(0.85 * SR), len(t) // 2)
    env = np.ones(len(t), dtype=np.float32)
    env[:atk] = np.sin(np.linspace(0, np.pi / 2, atk)) ** 2
    env[-rel:] = np.cos(np.linspace(0, np.pi / 2, rel)) ** 2
    return st * env[:, None]


def synth_pluck(freq, dur=0.55):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    env = np.exp(-t * 6.5) * (1 - np.exp(-t * 180))
    sig = 0.65 * np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 10)
    sig += 0.10 * np.sin(2 * np.pi * 3 * freq * t) * np.exp(-t * 16)
    return sig * env


def synth_kick(dur=0.28):
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = 42 + 88 * np.exp(-t * 28)
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = np.exp(-t * 10.5) * (1 - np.exp(-t * 400))
    return np.sin(phase) * env


def synth_shaker(dur=0.055):
    rng = np.random.default_rng(42)
    n = int(SR * dur)
    noise = rng.standard_normal(n).astype(np.float32)
    noise = bandpass(noise, 5500, 12000, order=2)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.sin(np.pi * t / dur) ** 2.2
    return noise * env


def synth_whoosh(dur=0.85, peak_freq=1800):
    rng = np.random.default_rng(7)
    n = int(SR * dur)
    noise = rng.standard_normal(n).astype(np.float32)
    t = np.linspace(0, 1, n, endpoint=False)
    env = np.sin(np.pi * t) ** 1.8
    # Sweep two bands for silky stereo whoosh
    low = lowpass(noise, 420, order=2) * np.sin(np.pi * np.clip(t * 1.15, 0, 1))
    mid = bandpass(noise, 500, peak_freq, order=2) * np.sin(np.pi * np.clip((t - 0.08) * 1.1, 0, 1))
    l = (low * 0.55 + mid * 0.65) * env
    r = (low * 0.55 + np.roll(mid, 180) * 0.65) * env
    return np.stack([l, r], axis=1) * 0.55


def synth_click():
    """Crisp Apple-trackpad tactile double-impulse click."""
    dur = 0.045
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    body = np.sin(2 * np.pi * 1850 * t) * np.exp(-t * 360)
    thump = np.sin(2 * np.pi * 240 * t) * np.exp(-t * 210)
    rng = np.random.default_rng(99)
    snap = highpass(rng.standard_normal(len(t)), 2800) * np.exp(-t * 480) * 0.45
    return (body * 0.55 + thump * 0.5 + snap) * 0.65


def synth_chime(freqs, dur=1.4, spread=0.055):
    total = int(SR * (dur + len(freqs) * spread + 0.1))
    out = np.zeros((total, 2), dtype=np.float32)
    for i, f in enumerate(freqs):
        t = np.linspace(0, dur, int(SR * dur), endpoint=False)
        sig = 0.55 * np.sin(2 * np.pi * f * t) + 0.22 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 3.8)
        env = (1 - np.exp(-t * 240)) * np.exp(-t * 2.8)
        pan = -0.4 + 0.8 * (i / max(len(freqs) - 1, 1))
        add_stereo(out, i * spread, sig * env, gain=0.22, pan=pan)
    return out


def synth_pop(freq=587.33):
    dur = 0.22
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    f = freq * (0.85 + 0.22 * (1 - np.exp(-t * 45)))
    phase = 2 * np.pi * np.cumsum(f) / SR
    env = (1 - np.exp(-t * 350)) * np.exp(-t * 16)
    return np.sin(phase) * env * 0.35


def build_music_bed():
    music = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    # Warm Apple-keynote progression: Fmaj7 -> G6 -> Em7 -> Am9
    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [196.00, 246.94, 293.66, 329.63],  # G6
        [164.81, 196.00, 246.94, 293.66],  # Em7
        [110.00, 220.00, 261.63, 329.63, 493.88],  # Am9
    ]
    bar = 3.75  # 16 bars? 8 bars * 3.75 = 30.0s! (BPM = 128 -> half-time feel)
    for b in range(8):
        t0 = b * bar
        chord = chords[b % len(chords)]
        # Brighten pad gradually after chaos ends
        bright = 620 if b < 1 else (980 if b < 2 else (1380 if b < 5 else (1750 if b < 7 else 1450)))
        gain = 0.085 if b == 0 else (0.125 if b < 4 else (0.145 if b < 7 else 0.13))
        for j, freq in enumerate(chord):
            add_stereo(music, t0, synth_note(freq, bar + 0.55, detune=0.0035, bright=bright), gain=gain / (0.85 + 0.12 * j))
        # Subtle warm bass note from bar 1 onward
        if b >= 1:
            bass_f = chord[0] / 2.0 if chord[0] > 140 else chord[0]
            add_stereo(music, t0, synth_note(bass_f, bar + 0.3, detune=0.001, bright=280), gain=0.22)

    # Minimal crisp pulse & melodic arpeggio (BPM=128 -> beat=0.46875s)
    beat = 60.0 / 128.0
    t_cur = 5.45  # Hero reveal starts pulsing gently
    idx = 0
    arp_scale = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]  # C major pentatonic
    while t_cur < 28.8:
        # Soft kick every 2 beats during energetic sections
        if idx % 2 == 0 and t_cur < 26.2:
            k_gain = 0.16 if t_cur < 17.5 else 0.23
            add_stereo(music, t_cur, synth_kick(), gain=k_gain)
        # Subtle shaker on off-beats
        if idx % 2 == 1 and 9.5 < t_cur < 26.0:
            add_stereo(music, t_cur, synth_shaker(), gain=0.032, pan=0.22 if (idx % 4 == 1) else -0.22)
        # Delicate glass-bell pluck arpeggio in sync & ecosystem acts
        if 10.2 < t_cur < 27.6:
            f = arp_scale[(idx * 2 + (idx // 4)) % len(arp_scale)]
            p_gain = 0.048 if t_cur < 17.8 else (0.068 if t_cur < 25.0 else 0.045)
            add_stereo(music, t_cur, synth_pluck(f), gain=p_gain, pan=np.sin(idx * 0.9) * 0.45)
        t_cur += beat
        idx += 1

    # Add gentle master reverb-like stereo echo tail on music
    delay = int(SR * 0.234)
    wet = np.zeros_like(music)
    wet[delay:, 0] = music[:-delay, 1] * 0.24
    wet[delay:, 1] = music[:-delay, 0] * 0.24
    delay2 = int(SR * 0.375)
    wet[delay2:] += music[:-delay2] * 0.14
    music = music + lowpass(wet, 3600, order=2)

    # Fade in (0.6s) and graceful fade out (2.2s)
    fi = int(SR * 0.6)
    fo = int(SR * 2.2)
    music[:fi] *= np.linspace(0, 1, fi)[:, None] ** 1.5
    music[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.8
    return music


def format_srt_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    vo_buf = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)
    timings = {"duration": DURATION, "fps": 30, "beats": {}}
    srt_lines = []

    cursor = 0.0
    for idx, beat in enumerate(BEATS):
        mp3_path = os.path.join(AUDIO_DIR, f"{beat['id']}.mp3")
        wav_path = os.path.join(AUDIO_DIR, f"{beat['id']}.wav")
        run_cmd([
            "edge-tts",
            "--voice", VOICE,
            f"--rate={beat['rate']}",
            "--text", beat["text"],
            "--write-media", mp3_path,
        ])
        run_cmd(["ffmpeg", "-y", "-i", mp3_path, "-ar", str(SR), "-ac", "1", wav_path])
        samples = trim_silence(load_wav_mono(wav_path))
        dur = len(samples) / SR
        start = max(beat["target_start"], cursor + 0.35)
        if start + dur > DURATION - 0.5:
            start = max(cursor + 0.15, DURATION - 0.5 - dur)
        end = start + dur
        cursor = end

        # Clean studio vocal EQ: gentle highpass + subtle presence lift
        samples = highpass(samples, 85, order=2)
        presence = bandpass(samples, 2200, 5200, order=2)
        samples = samples + presence * 0.22
        add_stereo(vo_buf, start, samples, gain=0.95, pan=0.0)

        timings["beats"][beat["id"]] = {
            "start": round(start, 3),
            "end": round(end, 3),
            "duration": round(dur, 3),
            "text": beat["text"],
        }
        srt_lines.append(f"{idx + 1}\n{format_srt_time(start)} --> {format_srt_time(end)}\n{beat['text']}\n")
        print(f"Beat {beat['id']:10s}: {start:5.2f}s -> {end:5.2f}s ({dur:.2f}s)")

    # Key animation event timestamps synced tightly to narration
    events = {
        "chaos_end": round(timings["beats"]["chaos"]["end"] + 0.18, 3),
        "hero_reveal": round(timings["beats"]["reveal"]["start"] - 0.15, 3),
        "cursor_enter": round(timings["beats"]["sync"]["start"] - 0.10, 3),
        "hover_kpi1": round(timings["beats"]["sync"]["start"] + 1.4, 3),
        "hover_kpi2": round(timings["beats"]["sync"]["start"] + 2.8, 3),
        "click_sync": round(timings["beats"]["sync"]["start"] + 4.35, 3),
        "cards_pop": round(timings["beats"]["sync"]["start"] + 4.55, 3),
        "phone_enter": round(timings["beats"]["ecosystem"]["start"] + 1.65, 3),
        "outro_start": round(timings["beats"]["outro"]["start"] - 0.25, 3),
    }
    # Clamp cleanly inside 30s timeline
    if events["click_sync"] > timings["beats"]["sync"]["end"] - 0.8:
        events["click_sync"] = round(timings["beats"]["sync"]["start"] + (timings["beats"]["sync"]["duration"] * 0.56), 3)
        events["cards_pop"] = round(events["click_sync"] + 0.22, 3)
    timings["events"] = events
    print("Events:", json.dumps(events, indent=2))

    # Build music & SFX
    music = build_music_bed()
    sfx = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float32)

    # Transition whoosh into Hero Reveal
    add_stereo(sfx, max(0.0, events["hero_reveal"] - 0.35), synth_whoosh(0.95, 2200), gain=0.65)
    # Soft hover ticks
    add_stereo(sfx, events["hover_kpi1"], synth_pop(740.0), gain=0.22, pan=-0.3)
    add_stereo(sfx, events["hover_kpi2"], synth_pop(880.0), gain=0.22, pan=0.25)
    # Crisp One-Click Sync tactile click + crystalline shimmer chord
    add_stereo(sfx, events["click_sync"], synth_click(), gain=0.95)
    add_stereo(sfx, events["click_sync"] + 0.04, synth_chime([523.25, 659.25, 783.99, 1046.5], dur=1.6, spread=0.045), gain=0.75)
    # Triple floating card pops
    for k, freq in enumerate([523.25, 659.25, 783.99]):
        add_stereo(sfx, events["cards_pop"] + k * 0.28, synth_pop(freq), gain=0.38, pan=-0.45 + 0.45 * k)
    # Smartphone companion glide-in whoosh + pop
    add_stereo(sfx, max(0.0, events["phone_enter"] - 0.25), synth_whoosh(0.75, 1600), gain=0.42)
    add_stereo(sfx, events["phone_enter"] + 0.22, synth_pop(987.77), gain=0.32, pan=0.5)
    # Outro logo reveal shimmer
    add_stereo(sfx, max(0.0, events["outro_start"] - 0.22), synth_whoosh(0.85, 2600), gain=0.45)
    add_stereo(sfx, events["outro_start"] + 0.10, synth_chime([261.63, 392.00, 523.25, 659.25, 987.77], dur=2.8, spread=0.07), gain=0.85)

    # Smooth ducking envelope from voiceover activity
    vo_mono = np.abs(vo_buf).mean(axis=1)
    win = int(SR * 0.14)
    env = np.convolve(vo_mono, np.ones(win) / win, mode="same")
    # Duck music cleanly when speech is active
    duck = np.clip(1.0 - 0.56 * np.clip(env / 0.06, 0.0, 1.0), 0.42, 1.0)
    music_ducked = music * duck[:, None]

    mix = vo_buf * 1.05 + music_ducked * 0.92 + sfx * 0.85
    # Gentle soft limiter + peak normalize to -1 dB (0.89)
    mix = np.tanh(mix * 1.05) / np.tanh(1.05)
    peak = np.max(np.abs(mix))
    if peak > 0:
        mix = mix * (0.89 / peak)

    wav_out = os.path.join(OUT_DIR, "master_audio.wav")
    mp3_out = os.path.join(OUT_DIR, "master_audio.mp3")
    wavfile.write(wav_out, SR, (mix * 32767.0).astype(np.int16))
    run_cmd(["ffmpeg", "-y", "-i", wav_out, "-b:a", "192k", mp3_out])

    with open(os.path.join(OUT_DIR, "captions.srt"), "w", encoding="utf-8") as f:
        f.write("\n".join(srt_lines))
    with open(os.path.join(OUT_DIR, "audio_timings.json"), "w", encoding="utf-8") as f:
        json.dump(timings, f, indent=2)

    print("Saved master audio:", wav_out, f"({len(mix)/SR:.2f}s)")


if __name__ == "__main__":
    main()
