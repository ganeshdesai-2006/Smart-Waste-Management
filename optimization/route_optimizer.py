"""Genetic Algorithm collection route optimization (SIMULATED DATA estimates).

Distances are Haversine straight-line estimates between fixed provisional
campus coordinates, NOT actual road distances. Coordinates are never modified.
"""

import math
import random

EARTH_RADIUS_METERS = 6371000.0


def haversine_meters(point1, point2):
    """Straight-line distance in meters between two (lat, lng) points."""
    lat1, lng1 = point1
    lat2, lng2 = point2
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * EARTH_RADIUS_METERS * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def calculate_distance(point1, point2):
    """Alias for haversine_meters; all route distances use meters consistently."""
    return haversine_meters(point1, point2)


def calculate_route_distance(route, locations, depot):
    """Total depot -> stops -> depot straight-line distance in meters."""
    if not route:
        return 0.0

    distance = 0.0
    current = depot
    for bin_name in route:
        nxt = locations[bin_name]
        distance += calculate_distance(current, nxt)
        current = nxt

    distance += calculate_distance(current, depot)
    return distance


def order_by_priority(bin_names, priority_scores):
    """Original (unoptimized) priority visiting order: most urgent first."""
    return sorted(
        list(bin_names),
        key=lambda name: (-float(priority_scores.get(name, 0.0)), str(name)),
    )


def optimize_route(locations, depot=(0, 0), generations=100, population_size=50,
                   seed=None, initial_routes=None):
    """Return (best_route, best_distance_meters) starting/ending at depot.

    Handles 0 and 1 selected bins deterministically. For 2+ bins, evolves a
    population of permutations using elitism + swap/reversal mutation. Any
    ``initial_routes`` (e.g. the unoptimized priority order) are seeded into
    the population so the result is never worse than the baseline.
    """
    bins = list(locations.keys())
    if not bins:
        return [], 0.0

    if len(bins) == 1:
        return bins, calculate_route_distance(bins, locations, depot)

    rng = random.Random(seed) if seed is not None else random
    generations = max(1, int(generations))
    population_size = max(4, int(population_size))
    elite_size = max(2, population_size // 5)

    population = []
    for route in (initial_routes or []):
        if sorted(route) == sorted(bins):
            population.append(list(route))
    while len(population) < population_size:
        route = bins.copy()
        rng.shuffle(route)
        population.append(route)
    population = population[:population_size]

    best_route = min(population, key=lambda r: calculate_route_distance(r, locations, depot))
    best_distance = calculate_route_distance(best_route, locations, depot)

    for _ in range(generations):
        population.sort(key=lambda r: calculate_route_distance(r, locations, depot))
        if calculate_route_distance(population[0], locations, depot) < best_distance:
            best_route = population[0].copy()
            best_distance = calculate_route_distance(best_route, locations, depot)

        new_population = [r.copy() for r in population[:elite_size]]
        while len(new_population) < population_size:
            parent = rng.choice(population[:max(elite_size, min(20, population_size))])
            child = parent.copy()
            i, j = rng.sample(range(len(child)), 2)
            if rng.random() < 0.25:
                # Segment reversal (2-opt style mutation).
                lo, hi = min(i, j), max(i, j)
                child[lo:hi + 1] = reversed(child[lo:hi + 1])
            else:
                child[i], child[j] = child[j], child[i]
            new_population.append(child)

        population = new_population

    return best_route, best_distance
