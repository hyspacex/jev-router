import heapq
from roombook.models import AllocationResult


def assign_rooms(rooms, meetings):
    cap_of = {room.number: room.capacity for room in rooms}
    free = sorted(cap_of)
    busy = []
    result = AllocationResult()
    for m in sorted(meetings, key=lambda m: (m.start, m.id)):
        while busy and busy[0][0] <= m.start:
            _, number = heapq.heappop(busy)
            heapq.heappush(free, number)
        skipped = []
        chosen = None
        while free:
            number = heapq.heappop(free)
            if cap_of[number] >= m.size:
                chosen = number
                break
            skipped.append(number)
        for number in skipped:
            heapq.heappush(free, number)
        if chosen is None:
            result.rejected.append(m.id)
            continue
        heapq.heappush(busy, (m.end, chosen))
        result.assignments[m.id] = chosen
    return result


def rejection_rate(result):
    total = len(result.assignments) + len(result.rejected)
    return len(result.rejected) / total if total else 0.0
