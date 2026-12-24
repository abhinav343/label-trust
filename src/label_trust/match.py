"""Pair each supernova with a comparable star or quasar."""

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching


def _separation_deg(ra1, dec1, ra2, dec2):
    ra1, dec1, ra2, dec2 = map(np.radians, (ra1, dec1, ra2, dec2))
    h = (np.sin((dec2 - dec1) / 2) ** 2
         + np.cos(dec1) * np.cos(dec2) * np.sin((ra2 - ra1) / 2) ** 2)
    return np.degrees(2 * np.arcsin(np.sqrt(h)))


def match_pairs(sn: pd.DataFrame, controls: pd.DataFrame, max_mag: float,
                max_deg: float = 0.5) -> pd.DataFrame:
    """Largest possible set of one-to-one pairs that satisfy every rule."""
    pairs = []
    if len(sn) and len(controls):
        def grid(column):
            return sn[column].to_numpy()[:, None], controls[column].to_numpy()[None, :]

        ra_s, ra_c = grid("ra")
        dec_s, dec_c = grid("dec")
        mag_s, mag_c = grid("mag")
        allowed = (_separation_deg(ra_s, dec_s, ra_c, dec_c) <= max_deg)
        allowed &= np.abs(mag_s - mag_c) <= max_mag
        for column in ("band", "version"):
            left, right = grid(column)
            allowed &= (left == right).astype(bool)
        partner = maximum_bipartite_matching(
            csr_matrix(allowed.astype(np.int8)), perm_type="column")
        sn_ids, control_ids = sn["object_id"].tolist(), controls["object_id"].tolist()
        pairs = [(sn_ids[i], control_ids[j]) for i, j in enumerate(partner) if j >= 0]
    return pd.DataFrame(pairs, columns=["sn_id", "control_id"])


def decide(pairs: int) -> str:
    if pairs >= 40:
        return "full"
    return "no-model" if pairs >= 20 else "rethink"
