import heapq
from roombook.models import AllocationResult


def assign_rooms(rooms, meetings):
    # one heap of free room numbers per distinct capacity
    buckets = {}
    for room in rooms:
        buckets.setdefault(room.capacity, []).append(room.number)
    for heap in buckets.values():
        heapq.heapify(heap)
    caps = sorted(buckets)
    cap_of = {room.number: room.capacity for room in rooms}
    busy = []
    result = AllocationResult()
    import bisect
    for m in sorted(meetings, key=lambda m: (m.start, m.id)):
        while busy and busy[0][0] <= m.start:
            _, number = heapq.heappop(busy)
            heapq.heappush(buckets[cap_of[number]], number)
        best = None
        for cap in caps[bisect.bisect_left(caps, m.size):]:
            heap = buckets[cap]
            if heap and (best is None or heap[0] < best[0]):
                best = (heap[0], cap)
        if best is None:
            result.rejected.append(m.id)
            continue
        heapq.heappop(buckets[best[1]])
        heapq.heappush(busy, (m.end, best[0]))
        result.assignments[m.id] = best[0]
    return result


def rejection_rate(result):
    total = len(result.assignments) + len(result.rejected)
    return len(result.rejected) / total if total else 0.0
