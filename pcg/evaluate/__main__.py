"""Run every evaluation. Pass --budget SECONDS to split a long run; run again to resume."""
import sys

from pcg.evaluate import expressive_range, fitness, personas

fitness.main(sys.argv[1:])
personas.main(sys.argv[1:])
expressive_range.main(sys.argv[1:])
