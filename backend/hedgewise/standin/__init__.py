"""Stand-in engine: Parth's prototype of Aha's and Sunny's slices.

It exists so the API, report and frontend can be built and tested against
real numbers before the team's own modules land. Aha and Sunny: adopt this
code, rewrite it, or replace it outright. The contract is
docs/ENGINE_INTERFACE.md, and backend/tests/ must keep passing. Once your
version is wired into hedgewise/engine.py, delete the matching file here,
except objective.py, which validation.py here still imports, so it goes last.
"""
