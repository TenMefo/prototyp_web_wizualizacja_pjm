"""Regression checks for repeated gesture names and subtitle timing."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"moduly/przygotowanie"))
from subtitles import Track, export_cues, parse_srt, read_sidecar

SRT = """1
00:00:02,250 --> 00:00:03,000
<i>Cześć</i>

2
00:00:03,500 --> 00:00:04,700
Cześć

3
00:00:05,100 --> 00:00:06,500
Dzień
dobry
"""


class SubtitleTests(unittest.TestCase):
    def test_text_srt_keeps_repeated_and_multiword_entries(self):
        for encoding in ("utf-8-sig","utf-16","cp1250"):
            with self.subTest(encoding=encoding), tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"gesty.srt"
                path.write_bytes(SRT.encode(encoding))
                track,cues=read_sidecar(path,6.1)
                self.assertEqual(track.file,"gesty.srt")
                self.assertEqual([cue.label for cue in cues],["Cześć","Cześć","Dzień dobry"])
                self.assertEqual([cue.start for cue in cues],[2.25,3.5,5.1])
                self.assertEqual(cues[-1].end,6.1)

    def test_embedded_timestamps_are_relative_to_video_start(self):
        cues=parse_srt(SRT,offset=2.5,duration=2.)
        self.assertEqual([(cue.start,cue.end) for cue in cues],[(0.,.5),(1.,2.)])

    def test_exports_each_occurrence_with_its_own_time_range(self):
        cues=parse_srt(SRT)
        with tempfile.TemporaryDirectory() as folder, patch(
            "subtitles.prepare_fragment",
            side_effect=lambda path,word,start,end,mirror: {"word":word,"source":{"startSeconds":start,"endSeconds":end}},
        ) as prepare:
            _,files,errors=export_cues("film.mkv",Track(1,"subrip","pol","",0.),cues,folder)
            self.assertEqual(errors,[])
            self.assertEqual(prepare.call_count,3)
            self.assertEqual(len(set(files)),3)
            first,second,third=[json.loads(path.read_text(encoding="utf-8")) for path in files]
            self.assertEqual(first["source"]["subtitle"]["occurrence"],1)
            self.assertEqual(second["source"]["subtitle"]["occurrence"],2)
            self.assertEqual(second["source"]["startSeconds"],3.5)
            self.assertEqual(third["word"],"Dzień dobry")


if __name__=="__main__":
    unittest.main()
