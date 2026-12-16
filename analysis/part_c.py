"""Sub-question c): the networks against G_rnd, by tracing depth, and Binance and Bybit side by side.

G_rnd (L02): pick two links a -> b and c -> d and exchange their targets (a -> d, c -> b), so every k_in and k_out
stays. A pick that would make a self-loop or a double link is skipped. 5 exchanges per link; each draw starts from G.
Hop-keeping G_rnd [beyond course]: the same, but only between two targets of the same hop class.

Tables: c_against_grnd (every network, depth, node set, measure and version of G_rnd), c_two_networks (a Binance
network and Bybit at the same depth) and c_without_small_links (the joined network on its links of at least 100 and
1,000 USD, G_rnd only). No file is read or written. run_analysis.py calls run.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import sparse

from depth import IndexedLinks, cut_to_depth, indexed_links, links_of_at_least, max_depth
from networks import Network

EXCHANGES_PER_LINK = 5
MAX_TRIES_PER_EXCHANGE = 400
MEASURES = ("R", "r", "r_kk", "pairs", "pair_share")
VERSIONS = ("G_rnd", "hop-keeping G_rnd [beyond course]")
NETWORKS = ("binance_joined", "binance_tron", "binance_eth", "bybit")
PAIRS = (("binance_joined", "bybit"), ("binance_tron", "bybit"), ("binance_eth", "bybit"))
WITHOUT_SMALL_LINKS = "binance_joined"     # the network of c_without_small_links
MIN_LINK_USD = (100, 1_000)


@dataclass(frozen=True, slots=True, eq=False)
class Job:
    """One network at one depth and node set, compared with its draws of G_rnd."""
    name: str
    depth: int
    nodes_kind: str
    draws: int
    seed: int
    links: IndexedLinks
    versions: tuple[str, ...] = VERSIONS


def run(networks: dict[str, Network], draws: int, seed: int) -> dict[str, pd.DataFrame]:
    """The tables of c). The jobs run in parallel processes. The registered network (binance_joined_form) is compared as
    a whole, at its full depth."""
    jobs = [job for name in NETWORKS if name in networks for job in jobs_by_depth(name, networks[name], draws, seed)]
    registered = networks.get("binance_joined_form")
    if registered is not None:
        jobs += [Job("binance_joined_form", max_depth(registered), kind, draws, seed, indexed_links(registered, kind))
                 for kind in ("whole", "followed")]
    with ProcessPoolExecutor(max_workers=max((os.cpu_count() or 4) - 2, 1)) as executor:
        against_grnd = compare_jobs(executor, jobs)
        tables = {"c_against_grnd": against_grnd, "c_two_networks": side_by_side(against_grnd)}
        if WITHOUT_SMALL_LINKS in networks:
            tables["c_without_small_links"] = without_small_links(executor, networks[WITHOUT_SMALL_LINKS], draws, seed)
    return tables


def compare_jobs(executor: ProcessPoolExecutor, jobs: list[Job]) -> pd.DataFrame:
    """The rows of every job, in the order of the jobs."""
    return pd.DataFrame([row for job_rows in executor.map(compare_with_grnd, jobs) for row in job_rows])


def jobs_by_depth(name: str, network: Network, draws: int, seed: int, min_link_usd: float = 0,
                  versions: tuple[str, ...] = VERSIONS) -> list[Job]:
    """A job for every depth from 1 to the whole trace, for the whole network and for the followed wallets. Links below
    min_link_usd are left out after the cut to the depth."""
    jobs = []
    for depth in range(1, max_depth(network) + 1):
        at_depth = links_of_at_least(cut_to_depth(network, depth), min_link_usd)
        jobs += [Job(name, depth, kind, draws, seed, indexed_links(at_depth, kind), versions)
                 for kind in ("whole", "followed")]
    return jobs


def without_small_links(executor: ProcessPoolExecutor, network: Network, draws: int, seed: int) -> pd.DataFrame:
    """The comparison with G_rnd on the links of at least each amount of MIN_LINK_USD."""
    tables = []
    for usd in MIN_LINK_USD:
        table = compare_jobs(executor, jobs_by_depth(network.name, network, draws, seed, usd, VERSIONS[:1]))
        table.insert(1, "min_link_usd", usd)
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def compare_with_grnd(job: Job) -> list[dict]:
    """The observed value of each measure against the draws of the job's versions of G_rnd. Draw d of version v has its
    own generator, default_rng([seed, v, d]), so a draw does not depend on the other draws. Nothing for fewer than 4
    links."""
    N, source, target = job.links.N, job.links.source, job.links.target
    L = len(source)
    head = {"network": job.name, "k": job.depth, "nodes": job.nodes_kind, "N": N, "L": L}
    if L < 4:
        return []
    k_out, k_in = np.bincount(source, minlength=N), np.bincount(target, minlength=N)
    observed = measures(N, source, target, k_out, k_in)
    rows = []
    for v, (version, hop_class) in enumerate(zip(VERSIONS, (None, job.links.hop_class))):
        if version not in job.versions:
            continue
        generators = [np.random.default_rng([job.seed, v, d]) for d in range(job.draws)]
        draws = pd.DataFrame([measures(N, source, exchange_targets(N, source, target, rng, hop_class), k_out, k_in)
                              for rng in generators])
        for measure in MEASURES:
            rows.append({**head, "measure": measure, "version": version,
                         **against_draws(observed[measure], draws[measure])})
    return rows


def against_draws(observed: float, draws: pd.Series) -> dict:
    """The observed value, the mean, min and max of the draws, how many draws lie at or above and at or below it,
    the verdict, and observed minus the mean."""
    return {"observed": observed, "mean": draws.mean(), "min": draws.min(), "max": draws.max(),
            "draws_at_or_above": int((draws >= observed).sum()), "draws_at_or_below": int((draws <= observed).sum()),
            "verdict": verdict(observed, draws), "deviation": observed - draws.mean()}


def measures(N: int, source: np.ndarray, target: np.ndarray, k_out: np.ndarray, k_in: np.ndarray) -> dict[str, float]:
    """R = L<-> / L (L02). r = the correlation over the links of k_out of the payer and k_in of the receiver.
    r_kk: the same with k = k_in + k_out at both ends and every link read in both directions; a pair linked both ways
    counts twice. (A^2)_ij counts the walks of length 2 from i to j (L02): pairs = the ordered pairs i != j with
    (A^2)_ij >= 2, two or more routes i -> m -> j that leave i and meet at j; pair_share = pairs / the pairs with
    (A^2)_ij >= 1. k_out and k_in stay those of G: an exchange of targets keeps them."""
    L = len(source)
    A = sparse.csr_matrix((np.ones(L, dtype=np.int64), (source, target)), shape=(N, N))
    A2 = (A @ A).tocoo()
    off_diagonal = A2.row != A2.col
    pairs = int((off_diagonal & (A2.data >= 2)).sum())
    pairs_with_a_walk = int((off_diagonal & (A2.data >= 1)).sum())
    k = k_in + k_out
    return {"R": float(A.multiply(A.T).sum()) / L, "pairs": pairs,
            "pair_share": pairs / pairs_with_a_walk if pairs_with_a_walk else np.nan,
            "r": pearson(k_out[source], k_in[target]),
            "r_kk": pearson(np.concatenate([k[source], k[target]]), np.concatenate([k[target], k[source]]))}


def pearson(x: np.ndarray, y: np.ndarray) -> float:
    """The Pearson correlation of x and y; nan for fewer than 2 values or no spread."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if len(x) < 2 or x.std() == 0 or y.std() == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def exchange_targets(N: int, source: np.ndarray, target: np.ndarray, rng: np.random.Generator,
                     hop_class: np.ndarray | None = None) -> np.ndarray:
    """The targets after EXCHANGES_PER_LINK * L exchanges (or MAX_TRIES_PER_EXCHANGE times as many picks). The links
    are drawn in pairs (i, j), 2 * goal pairs at a time; a link a -> b is stored as the integer a * N + b. With
    hop_class, only targets of the same class are exchanged."""
    sources, targets = source.tolist(), target.tolist()
    classes = None if hop_class is None else hop_class.tolist()
    L = len(sources)
    present = {a * N + b for a, b in zip(sources, targets)}
    goal = EXCHANGES_PER_LINK * L
    done = tries = 0
    while done < goal and tries < MAX_TRIES_PER_EXCHANGE * goal:
        for i, j in rng.integers(L, size=(2 * goal, 2)).tolist():
            tries += 1
            a, b, c, d = sources[i], targets[i], sources[j], targets[j]
            if b == d or a == d or c == b:
                continue
            if classes is not None and classes[b] != classes[d]:
                continue
            if a * N + d in present or c * N + b in present:
                continue
            present.remove(a * N + b)
            present.remove(c * N + d)
            present.add(a * N + d)
            present.add(c * N + b)
            targets[i], targets[j] = d, b
            done += 1
            if done >= goal:
                break
    return np.asarray(targets)


def verdict(observed: float, draws: pd.Series) -> str:
    """above all draws, below all draws, inside their range, or n/a."""
    if np.isnan(observed) or draws.isna().all():
        return "n/a"
    return "above all" if observed > draws.max() else "below all" if observed < draws.min() else "inside"


def side_by_side(against_grnd: pd.DataFrame) -> pd.DataFrame:
    """Each Binance network of PAIRS next to Bybit at the same depth, node set and measure (G_rnd only)."""
    grnd = against_grnd[against_grnd.version == "G_rnd"]
    rows = []
    for binance, bybit in PAIRS:
        both = grnd[grnd.network == binance].merge(grnd[grnd.network == bybit], on=["k", "nodes", "measure"],
                                                   suffixes=("_binance", "_bybit"))
        rows += [side_by_side_row(binance, pair) for pair in both.to_dict("records")]
    return pd.DataFrame(rows)


def side_by_side_row(binance: str, pair: dict) -> dict:
    """One row of c_two_networks."""
    row = {"binance_network": binance, "k": pair["k"], "nodes": pair["nodes"], "measure": pair["measure"]}
    for case in ("binance", "bybit"):
        row |= {f"N_{case}": pair[f"N_{case}"], f"L_{case}": pair[f"L_{case}"],
                f"observed_{case}": pair[f"observed_{case}"], f"G_rnd_{case}": pair[f"mean_{case}"],
                f"deviation_{case}": pair[f"deviation_{case}"], f"verdict_{case}": pair[f"verdict_{case}"]}
    row["same_side"] = same_side(pair["verdict_binance"], pair["verdict_bybit"])
    return row


def same_side(verdict_binance: str, verdict_bybit: str) -> str:
    """yes: both above all draws or both below all; both inside; or no."""
    if verdict_binance == verdict_bybit and verdict_binance in ("above all", "below all"):
        return "yes"
    return "both inside" if verdict_binance == verdict_bybit == "inside" else "no"
