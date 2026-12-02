"""The `canary` command-line tool. Each command is one function below."""  # what this file does

import typer  # turns Python functions into terminal commands

from canary import __version__  # the package version
from canary.config import RESULTS_DIR  # public results folder

app = typer.Typer(help="Canary: early-warning risk engine.", no_args_is_help=True)  # the app; no args -> show help


@app.command()  # `canary version`
def version() -> None:  # print the version
    print(__version__)  # e.g. 0.0.1


@app.command("probe-sources")  # `canary probe-sources`
def probe_sources() -> None:  # check that each official source downloads by script
    from canary import probe  # imported here so other commands stay fast

    for row in probe.run(RESULTS_DIR / "source_probe.md"):  # run every probe and save the table
        print(row)  # show each result in the terminal


@app.command("iceberg-check")  # `canary iceberg-check`
def iceberg_check() -> None:  # write and read one Iceberg table
    from canary import iceberg_check as ic  # imported here so other commands stay fast

    result = ic.run()  # do the round-trip
    print(result)  # show the numbers
    raise typer.Exit(code=0 if result["ok"] else 1)  # non-zero exit code if it failed


@app.command()  # `canary killshot`
def killshot() -> None:  # run the Phase 0 VaR feasibility test
    from canary import killshot as ks  # imported here so other commands stay fast

    print(ks.run())  # run it and show the summary


if __name__ == "__main__":  # allows `python -m canary.cli`
    app()  # start the command-line tool
