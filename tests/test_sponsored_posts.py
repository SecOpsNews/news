import importlib.util
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "_python"))
spec = importlib.util.spec_from_file_location("feed_generator", ROOT / "_python" / "feed-generator.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

POSTS = [
    {
        "sponsor": "Acme Security",
        "title": "Why your CI logs leak keys",
        "summary": "A short guide to finding secrets in build output.",
        "url": "https://example.com/ci-logs",
        "start": "2026-12-10",
        "end": "2026-12-16",
    },
    {
        "sponsor": "Old Co",
        "title": "Last month's post",
        "summary": "Done.",
        "url": "https://example.org/old",
        "start": "2026-11-01",
        "end": "2026-11-07",
    },
]


def issue(title, labels=()):
    return {
        "title": title,
        "body": "A body.\n\n<https://example.com/x>",
        "html_url": "https://github.com/SecOpsNews/news/issues/1",
        "created_at": "2026-12-10T08:00:00Z",
        "labels": [{"name": n} for n in labels],
    }


def test_active_posts_include_start_and_end_days():
    assert [p["sponsor"] for p in gen.active_sponsored_posts(POSTS, date(2026, 12, 10))] == ["Acme Security"]
    assert [p["sponsor"] for p in gen.active_sponsored_posts(POSTS, date(2026, 12, 16))] == ["Acme Security"]


def test_posts_outside_their_dates_are_left_out():
    assert gen.active_sponsored_posts(POSTS, date(2026, 12, 9)) == []
    assert gen.active_sponsored_posts(POSTS, date(2026, 12, 17)) == []


def test_dates_may_be_date_objects_or_strings():
    posts = [dict(POSTS[0], start=date(2026, 12, 10), end=date(2026, 12, 16))]
    assert len(gen.active_sponsored_posts(posts, date(2026, 12, 12))) == 1


def test_no_posts_means_nothing_active():
    assert gen.active_sponsored_posts(None, date(2026, 12, 12)) == []
    assert gen.active_sponsored_posts([], date(2026, 12, 12)) == []


def test_issues_labelled_sponsored_are_not_dashboard_items():
    items = gen.build_items([
        issue("[Sponsored] Why your CI logs leak keys", labels=["sponsored"]),
        issue("[TroyHunt] A real blog post", labels=["TroyHunt"]),
    ])
    assert [i["title"] for i in items] == ["A real blog post"]


def test_issue_without_labels_key_still_parses():
    bare = issue("[TroyHunt] A real blog post")
    del bare["labels"]
    assert len(gen.build_items([bare])) == 1


def data_with_blogs():
    items = [
        {"source": "Troy Hunt", "category": "blog", "title": f"Post {n}", "url": f"https://example.com/{n}",
         "published": "2026-12-10T08:00:00Z", "summary": "", "critical": False}
        for n in range(6)
    ]
    return gen.build_data(items, now=datetime(2026, 12, 12, 7, 17, tzinfo=timezone.utc))


def test_rundown_lists_active_sponsored_post_first_in_blogs():
    rundown = gen.build_rundown(data_with_blogs(), POSTS)
    first = rundown["blogs"]["items"][0]
    assert first["title"] == "Why your CI logs leak keys"
    assert first["url"] == "https://example.com/ci-logs?r=thechelsuk"
    assert first["source"] == "Sponsored · Acme Security"
    assert len(rundown["blogs"]["items"]) == 5


def test_rundown_more_count_ignores_sponsored_posts():
    blogs = gen.build_rundown(data_with_blogs(), POSTS)["blogs"]
    assert blogs["total"] - len(blogs["items"]) == 2


def test_rundown_without_active_posts_is_unchanged():
    data = data_with_blogs()
    assert gen.build_rundown(data, [])["blogs"] == gen.build_rundown(data)["blogs"]
    assert all("Sponsored" not in i["source"] for i in gen.build_rundown(data, [POSTS[1]])["blogs"]["items"])


def test_referral_tag_is_added_to_a_plain_url():
    assert gen.with_referral("https://example.com/post") == "https://example.com/post?r=thechelsuk"


def test_referral_tag_joins_an_existing_query_string():
    assert gen.with_referral("https://example.com/post?a=1") == "https://example.com/post?a=1&r=thechelsuk"
