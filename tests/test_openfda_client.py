import unittest
from unittest.mock import MagicMock, patch

import requests

from src.openfda_client import build_request_params, fetch_all_records, fetch_page


def make_response(status_code=200, payload=None):
    response = MagicMock(spec=requests.Response)
    response.status_code = status_code
    response.json.return_value = payload or {}
    if status_code >= 400:
        response.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
    return response


class TestOpenFDAClient(unittest.TestCase):
    def test_build_request_params_omits_blank_api_key_and_clamps_limits(self):
        params = build_request_params("test", limit=5000, skip=-10, api_key="  ")
        self.assertEqual(params, {"search": "test", "limit": 1000, "skip": 0})

    def test_build_request_params_includes_trimmed_api_key(self):
        params = build_request_params("test", limit=25, skip=50, api_key=" my_key ")
        self.assertEqual(params["api_key"], "my_key")
        self.assertEqual(params["limit"], 25)
        self.assertEqual(params["skip"], 50)

    def test_fetch_page_returns_empty_results_on_404(self):
        session = MagicMock()
        session.get.return_value = make_response(status_code=404)
        result = fetch_page("no_match", session=session)
        self.assertEqual(result, {"results": []})

    @patch("src.openfda_client.time.sleep")
    def test_fetch_page_retries_on_429_then_succeeds(self, mock_sleep):
        session = MagicMock()
        session.get.side_effect = [
            make_response(status_code=429),
            make_response(status_code=200, payload={"results": [{"safetyreportid": "1"}]}),
        ]
        result = fetch_page("semaglutide", max_retries=2, backoff_seconds=0.5, session=session)
        self.assertEqual(result["results"], [{"safetyreportid": "1"}])
        self.assertEqual(session.get.call_count, 2)
        mock_sleep.assert_called_once_with(0.5)

    def test_fetch_all_records_paginates_until_short_page(self):
        session = MagicMock()
        session.get.side_effect = [
            make_response(status_code=200, payload={"results": [{"id": 1}, {"id": 2}]}),
            make_response(status_code=200, payload={"results": [{"id": 3}]}),
        ]
        records = fetch_all_records("semaglutide", max_records=10, page_size=2, session=session)
        self.assertEqual(records, [{"id": 1}, {"id": 2}, {"id": 3}])
        self.assertEqual(session.get.call_count, 2)
        first_skip = session.get.call_args_list[0].kwargs["params"]["skip"]
        second_skip = session.get.call_args_list[1].kwargs["params"]["skip"]
        self.assertEqual(first_skip, 0)
        self.assertEqual(second_skip, 2)

    def test_fetch_all_records_respects_max_records(self):
        session = MagicMock()
        session.get.return_value = make_response(
            status_code=200,
            payload={"results": [{"id": 1}, {"id": 2}, {"id": 3}]},
        )
        records = fetch_all_records("semaglutide", max_records=2, page_size=3, session=session)
        self.assertEqual(records, [{"id": 1}, {"id": 2}])


if __name__ == "__main__":
    unittest.main()
