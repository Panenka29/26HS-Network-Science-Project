"""Where the steps read and write: the folder of the code and the data folder inside it.

The code folder (data_collection/) holds the seed files (seeds/), the followed tokens with their fixed prices
(tokens.csv) and, if someone made it, a folder of local third-party lists that is not part of the repository
(external/). The data folder (data/) holds Dune's
lists of exchange wallets (labels/) and one folder per case: its seeds.csv, freezes.csv and logs, and its snapshot
folders. The scripts work in the folders of this code (Folders.of_code()) and hand them to the package.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Folders:
    """The folder of the code and the data folder that the steps read and write."""
    code: Path      # data_collection/: seeds/, tokens.csv, external/
    data: Path      # data_collection/data/: labels/ and one folder per case

    @classmethod
    def of_code(cls) -> Folders:
        """The folder of this code and the data folder inside it, where the scripts read and write."""
        code = Path(__file__).parent.parent
        return cls(code, code / "data")

    def case(self, case: str) -> Path:
        """The folder of a case: data/<case>/."""
        return self.data / case

    @property
    def seeds(self) -> Path:
        """The seed files: seeds/ in the code folder."""
        return self.code / "seeds"

    @property
    def tokens(self) -> Path:
        """The followed tokens and their fixed prices: tokens.csv in the code folder."""
        return self.code / "tokens.csv"

    @property
    def labels(self) -> Path:
        """Dune's lists of exchange wallets: data/labels/."""
        return self.data / "labels"
