#!/usr/bin/env python3
"""
Generate yeti sound effects as WAV files, then convert to OGG for Luanti.

Requires ffmpeg on the system for WAV→OGG conversion.
  Install: sudo apt install ffmpeg

Produces: sounds/yeti_random.ogg, yeti_attack.ogg, yeti_damage.ogg, yeti_death.ogg
"""

import struct
import math
import wave
import os
import subprocess
import shutil

SAMPLE_RATE = 22050
SOUNDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")


def generate_samples(duration, base_freq, attack=0.05, harmonics=None, noise_amt=0.1):
    """Generate growl/roar samples.

    Args:
        duration: Length in seconds
        base_freq: Fundamental frequency in Hz
        attack: Attack time in seconds
        harmonics: List of (freq_multiplier, amplitude) pairs
        noise_amt: Amount of noise/grit (0-1)
    """
    if harmonics is None:
        harmonics = [(1.0, 0.6), (1.5, 0.25), (2.5, 0.1), (3.5, 0.05)]

    n_samples = int(SAMPLE_RATE * duration)
    samples = []

    # Simple LCG for deterministic noise
    noise_state = 12345

    for i in range(n_samples):
        t = i / SAMPLE_RATE
        progress = t / duration

        # Envelope: quick attack, sustain, fade out
        if t < attack:
            env = t / attack
        elif progress < 0.7:
            env = 1.0
        else:
            env = max(0.0, 1.0 - (progress - 0.7) / 0.3)

        # Vibrato on the fundamental
        freq = base_freq + 15 * math.sin(2 * math.pi * 4.5 * t)

        # Sum harmonics
        sample = 0.0
        for mult, amp in harmonics:
            sample += amp * math.sin(2 * math.pi * freq * mult * t)

        # Add grit/noise
        noise_state = (noise_state * 1103515245 + 12345) & 0x7FFFFFFF
        noise = (noise_state / 0x7FFFFFFF) * 2.0 - 1.0
        sample += noise_amt * noise

        sample *= env
        samples.append(int(max(-32767, min(32767, sample * 32767))))

    return samples


def write_wav(filename, samples):
    """Write mono 16-bit WAV file."""
    with wave.open(filename, "w") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def convert_wav_to_ogg(wav_path, ogg_path):
    """Convert WAV to OGG using ffmpeg."""
    result = subprocess.run(
        ["ffmpeg", "-y", "-i", wav_path, "-acodec", "libvorbis", "-q:a", "3", ogg_path],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"  ffmpeg error: {result.stderr[:200]}")
        return False
    return True


def main():
    os.makedirs(SOUNDS_DIR, exist_ok=True)

    has_ffmpeg = shutil.which("ffmpeg") is not None

    sounds = {
        "yeti_random": {
            "duration": 0.8, "base_freq": 75, "attack": 0.1,
            "harmonics": [(1.0, 0.5), (1.5, 0.3), (2.0, 0.15), (3.0, 0.05)],
            "noise_amt": 0.08,
        },
        "yeti_attack": {
            "duration": 0.5, "base_freq": 110, "attack": 0.02,
            "harmonics": [(1.0, 0.6), (1.5, 0.25), (2.5, 0.1), (4.0, 0.05)],
            "noise_amt": 0.15,
        },
        "yeti_damage": {
            "duration": 0.4, "base_freq": 130, "attack": 0.01,
            "harmonics": [(1.0, 0.5), (2.0, 0.3), (3.0, 0.15)],
            "noise_amt": 0.12,
        },
        "yeti_death": {
            "duration": 1.5, "base_freq": 55, "attack": 0.05,
            "harmonics": [(1.0, 0.6), (1.3, 0.3), (2.0, 0.1)],
            "noise_amt": 0.06,
        },
    }

    print("Generating yeti sounds...")
    for name, params in sounds.items():
        wav_path = os.path.join(SOUNDS_DIR, f"{name}.wav")
        ogg_path = os.path.join(SOUNDS_DIR, f"{name}.ogg")

        samples = generate_samples(**params)
        write_wav(wav_path, samples)
        print(f"  {name}.wav ({os.path.getsize(wav_path):,} bytes)")

        if has_ffmpeg:
            if convert_wav_to_ogg(wav_path, ogg_path):
                os.remove(wav_path)
                print(f"  -> {name}.ogg ({os.path.getsize(ogg_path):,} bytes)")
            else:
                print(f"  Failed to convert {name}.wav to .ogg")
        else:
            print(f"  (skipping .ogg conversion — ffmpeg not found)")

    if not has_ffmpeg:
        print("\nffmpeg not found. To convert WAV to OGG, install ffmpeg:")
        print("  sudo apt install ffmpeg")
        print("Then re-run this script, or manually convert:")
        print("  for f in sounds/*.wav; do ffmpeg -i \"$f\" -acodec libvorbis \"${f%.wav}.ogg\"; done")

    print("\nDone!")


if __name__ == "__main__":
    main()
