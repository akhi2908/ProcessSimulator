"""ureasim command line: generate | replay | describe (plantsim.cli for this unit)."""
from plantsim.cli import make_cli

from .unit import UNIT

main = make_cli(UNIT)

if __name__ == "__main__":
    main()
