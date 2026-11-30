from collections import defaultdict, Counter      # الـ imports دايماً فوق الملف
from math import exp
MIN_VOTES = 5 
CONFIDENCE_SCALE = 8
def find_matches(query_pairs, index):
    votes = defaultdict(Counter)
    for h, t_query in query_pairs:
        for recitation_id, t_song in index.lookup(h):
            votes[recitation_id][t_song - t_query] += 1
    return votes


def pick_winner(votes):      
    best_id, best_delta, best_count, second_count = None, 0, 0, 0  
    for recitation_id, deltas in votes.items():
        top_delta, top_count =0, 0
        for delta,count in deltas.items():
            if count>top_count :
                top_delta,top_count=delta, count
        if top_count>best_count:
            second_count =best_count
            best_id, best_delta, best_count = recitation_id, top_delta, top_count
        elif top_count>second_count:
            second_count=top_count
    return best_id, best_delta, best_count, second_count


def compute_confidence(best, second):
    if best <= 0:
        return 0.0
    gap = 1 - second / best
    strength =1- exp(-best / CONFIDENCE_SCALE)
    return gap * strength

def match(query_pairs, index, min_votes=MIN_VOTES):
    votes = find_matches(query_pairs, index)
    best_id, best_delta, best_count, second_count = pick_winner(votes)

    if best_id is None or best_count < min_votes:
        return None

    return {
        "recitation_id": best_id,
        "offset_frames": best_delta,
        "votes": best_count,
        "confidence": compute_confidence(best_count, second_count),
    }