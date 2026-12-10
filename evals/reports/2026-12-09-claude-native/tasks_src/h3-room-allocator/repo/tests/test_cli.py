import json

from roombook.cli import main


def test_cli_json(tmp_path, capsys):
    (tmp_path / "rooms.csv").write_text("number,capacity\n5,4\n2,10\n")
    (tmp_path / "meetings.csv").write_text(
        "id,start,end,size\nm1,0,60,3\nm2,30,90,8\nm3,30,40,2\n"
    )
    assert main([str(tmp_path / "rooms.csv"), str(tmp_path / "meetings.csv"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["assigned"] == 2
    assert data["rejected"] == 1
    assert data["first_rejected"] == ["m2"]
    assert data["conflicting_pairs"] == 3
    assert data["peak_concurrency"] == 3
