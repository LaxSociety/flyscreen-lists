import json
from pathlib import Path

from blocklists.__main__ import summary
from blocklists.apps import APPS, newest_versions

from .helpers import ProjectTest


def release(tag, **more):
    return {"tag_name": tag, "draft": False, "prerelease": False, **more}


class NewestVersions(ProjectTest):
    def answers(self, **apps):
        for app, answer in apps.items():
            self.write(f"newest/{app}.json", answer if isinstance(answer, str) else json.dumps(answer))
        return self.root / "newest"

    def test_both_numbers_reach_the_manifest_and_the_summary(self):
        folder = self.answers(flyscreen_chrome=release("v2027.102.21"), flyscreen_android=release("v0.5.0"))
        manifest = self.build(newest=folder)
        self.assertEqual(manifest["newest_versions"], {"flyscreen_chrome": "2027.102.21", "flyscreen_android": "0.5.0"})
        self.assertEqual(json.loads((self.out / "manifest.json").read_text()), manifest)
        self.assertIn("flyscreen_chrome 2027.102.21, flyscreen_android 0.5.0", summary(manifest, {}))

    def test_an_odd_answer_takes_out_only_its_own_line(self):
        odd = [
            "", "{", "[]", "null", '"v1.2.3"', {"message": "Not Found", "status": "404"},
            release("v1.2.3", draft=True), release("v1.2.3", prerelease=True), release("v1.2.3", draft=None),
            {"tag_name": "v1.2.3"}, release(None), release(123), release(["v1.2.3"]),
            *(release(tag) for tag in (
                "", "v", "1.2.3", "V1.2.3", "v1.2", "v1.2.3.4", "v1.2.3-beta", "v1.2.3\n", " v1.2.3", "v01.2.3",
                "v1.2.100000", "v1..3", "v-1.2.3", "v1.2.٣", "nightly", "v1.2.3 <b>", "https://example.org/v1.2.3",
            )),
        ]  # fmt: skip
        for answer in odd:
            with self.subTest(answer=answer):
                said = []
                folder = self.answers(flyscreen_chrome=answer, flyscreen_android=release("v0.5.0"))
                self.assertEqual(newest_versions(folder, said.append), {"flyscreen_android": "0.5.0"})
                self.assertEqual(len(said), 1)
                self.assertIn("flyscreen_chrome", said[0])

    def test_without_any_answer_the_lists_are_exactly_as_before(self):
        before = self.build()
        files = {path.name: path.read_bytes() for path in self.out.iterdir()}
        self.assertNotIn("newest_versions", before)
        self.assertEqual(self.build(newest=self.root / "nothing-here"), before)
        self.assertEqual({path.name: path.read_bytes() for path in self.out.iterdir()}, files)
        self.assertIn("none could be read", summary(before, {}))

    def test_the_daily_run_asks_for_the_two_apps_we_know(self):
        steps = (Path(__file__).parent.parent / ".github/workflows/lists.yml").read_text("utf-8")
        asked = [line.split()[1] for line in steps.splitlines() if line.strip().startswith("look flyscreen")]
        self.assertEqual(tuple(asked), APPS)
