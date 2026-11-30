import random
from math import sqrt

NOISE_LEVELS=[None,20,10,5,0]

def add_noise(samples,snr_db):
    if snr_db is None:
        return list(samples)
    signals_power=sum(x*x for x in samples)/len(samples)
    noise_power=signals_power/(10**(snr_db/10))
    sigma=sqrt(noise_power)
    return [x+random.gauss(0,sigma)for x in samples]


def level_name(level):
    return "Clean" if level is None else f"{level} dB"

def mean(values):
    return sum(values)/len(values)if values else 0.0

def evaluate(recognizer, songs, n_clips=200, clip_seconds=3,
             noise_levels=NOISE_LEVELS, seed=0, progress=None):
    random.seed(seed)
    clip_len = int(clip_seconds * recognizer.sample_rate)
    song_ids = list(songs)

    correct = {level: 0 for level in noise_levels}
    total = {level: 0 for level in noise_levels}
    query_times, matching_times, lookup_times = [], [], []

    for i in range(n_clips):
        level = noise_levels[i % len(noise_levels)]
        song_id = random.choice(song_ids)
        samples = songs[song_id]
        start = random.randrange(0, len(samples) - clip_len)
        clip = add_noise(samples[start:start + clip_len], level)

        result = recognizer.identify(clip)

        total[level] += 1
        if result.matched and result.recitation_id == song_id:
            correct[level] += 1
        query_times.append(result.query_t)
        matching_times.append(result.matching_t)
        lookup_times.append(result.avg_lookup_t)

        if progress:
            progress(i + 1, n_clips)

    accuracy_by_noise = {
        level_name(level): correct[level] / total[level] if total[level] else 0.0
        for level in noise_levels
    }
    return {
        "accuracy": sum(correct.values()) / n_clips,
        "accuracy_by_noise": accuracy_by_noise,
        "mean_query_time": mean(query_times),
        "mean_matching_time": mean(matching_times),
        "mean_lookup_time": mean(lookup_times),
    }