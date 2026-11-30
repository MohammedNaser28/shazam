import time
from dataclasses import dataclass
from .matcher import match
@dataclass
class recognitionresult:
    matched: bool
    recitation_id: int | None
    title: str | None
    confidence: float
    start_sec: float
    query_t: float
    matching_t: float
    avg_lookup_t: float


class recognizer:
    def  __init__(self, index, recitation_db, extract_fingerprints,
                 sample_rate, hop_size, min_confidence=0.7):
        self.index = index
        self.recitation_db = recitation_db
        self.extract_fingerprints = extract_fingerprints
        self.sample_rate = sample_rate
        self.hop_size = hop_size
        self.min_confidence = min_confidence

    def identify(self,samples):
        t0=time.perf_counter()
        query_pairs=self.extract_fingerprints(samples,self.sample_rate)
        t1=time.perf_counter()

        lookups_b=len(self.index.lookup_times)
        result=match(query_pairs,self.index)
        t2=time.perf_counter()

        new_lookups=self.index.lookup_times[lookups_b:]
        avg_lookup=sum(new_lookups)/len(new_lookups)if new_lookups else 0.0

        confidence=result["confidence"] if result else 0.0
        matched =result is not None and confidence>= self.min_confidence

        title,start_sec=None, 0.0
        recitation_id =result["recitation_id"] if matched else None
        if matched:
            info=self.recitation_db.get_info(result["recitation_id"])
            title=f"{info['surah_name']} - {info['reciter']}"
            start_sec=result["offset_frames"]*self.hop_size/self.sample_rate

        return recognitionresult(
            matched=matched,
            recitation_id=recitation_id,
            title=title,
            confidence=confidence,
            start_sec=start_sec,
            query_t=t1-t0,
            matching_t=t2-t1,
            avg_lookup_t=avg_lookup,

        )