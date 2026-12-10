# Lab 6 Bug Report

Each bug was applied to `app/routers/artworks.py` one at a time, `pytest` was run, and the change was undone before the next one.

| Bug | Test(s) that failed |
| --- | --- |
| 1 | `test_create_artwork` failed. `test_create_artwork_is_saved`, `test_create_duplicate`, `test_create_duplicate_ignores_case`, `test_update_artwork`, `test_update_same_title_and_artist_is_allowed` and `test_delete_artwork` errored, because the `created_artwork` fixture asserts a `201`. |
| 2 | `test_create_duplicate_ignores_case` |
| 3 | `test_update_same_title_and_artist_is_allowed` |
| 4 | `test_delete_artwork` |
| 5 | `test_filter_by_artist[partial-da-vinci]`, `test_filter_by_artist[partial-monet]` |

Every bug was caught by at least one test, so no extra tests were needed.
