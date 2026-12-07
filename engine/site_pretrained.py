"""Experimental TabForestPFN blend for external checks with high measurement coverage."""

from __future__ import annotations

from hashlib import file_digest
from pathlib import Path

import numpy as np
import pandas as pd

CHECKPOINT_SHA256 = "2ee2684b9e193f03c0a4f1579bf7b8cddc3b82ec3a2f8fb1b160d7eff79b33e0"
FEATURE_LIMIT = 100
MINIMUM_COVERAGE = 0.85
MAXIMUM_SHARE = 0.5


def _tabforest_probabilities(
    train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame, checkpoint: Path
) -> np.ndarray:
    with checkpoint.open("rb") as file:
        if file_digest(file, "sha256").hexdigest() != CHECKPOINT_SHA256:
            raise ValueError("TabForestPFN checkpoint SHA-256 differs from the pinned research artifact")

    import torch
    from tabularbench.data.preprocessor import Preprocessor
    from tabularbench.models.foundation.foundation_transformer import FoundationTransformer

    # The site benchmark supplies numeric measurements and numeric codes for categories.
    learning, checking = (table.apply(pd.to_numeric).to_numpy(dtype=float, na_value=np.nan) for table in (train, check))
    observed = np.isfinite(learning)
    intermittent = observed.any(axis=0) & ~observed.all(axis=0)
    learning, checking = (np.c_[table, np.isfinite(table[:, intermittent])] for table in (learning, checking))
    prep = Preprocessor(FEATURE_LIMIT, use_quantile_transformer=True, use_feature_count_scaling=True)
    prep.fit(learning.copy(), labels)
    support, query = (
        torch.as_tensor(prep.transform(table.copy()), dtype=torch.float32)[None]
        for table in (
            learning,
            checking,
        )
    )
    outcomes = torch.tensor(labels, dtype=torch.long)[None]
    model = FoundationTransformer(
        n_features=FEATURE_LIMIT,
        n_classes=10,
        dim=512,
        n_layers=12,
        n_heads=4,
        attn_dropout=0.0,
        y_as_float_embedding=True,
        use_pretrained_weights=False,
        path_to_weights=None,
    )
    model.load_state_dict(torch.load(checkpoint, map_location="cpu", weights_only=True, mmap=True))
    model.eval()
    with torch.inference_mode():
        return model(support, outcomes, query)[0, :, :2].softmax(-1)[:, 1].numpy()


def blend_tabforest_risk(
    train: pd.DataFrame, labels: np.ndarray, check: pd.DataFrame, forecast: np.ndarray, checkpoint: Path
) -> np.ndarray:
    """Blend estimates for the current row according to its observed measurements."""
    share = MAXIMUM_SHARE * np.clip(
        (check.notna().mean(axis=1).to_numpy() - MINIMUM_COVERAGE) / (1 - MINIMUM_COVERAGE), 0, 1
    )
    eligible = share > 0
    if not eligible.any():
        return forecast
    alternative = _tabforest_probabilities(train, labels, check.loc[eligible], checkpoint)
    blended = forecast.copy()
    blended[eligible] = share[eligible] * alternative + (1 - share[eligible]) * forecast[eligible]
    return blended
