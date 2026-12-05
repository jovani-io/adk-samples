# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Runnability tests: the entry points that `adk run app` and
`uvicorn app.fast_api_app:app` need at startup are wired correctly."""

from fastapi import FastAPI
from google.adk.agents import Agent
from google.adk.apps import App

import app
import app.agent


def test_adk_run_runnability() -> None:
    assert hasattr(app, "agent")
    assert isinstance(app.agent.root_agent, Agent)
    assert len(app.agent.root_agent.tools) > 0, (
        "root_agent has no tools registered."
    )
    assert isinstance(app.agent.app, App)


def test_web_server_runnability() -> None:
    import app.fast_api_app

    assert isinstance(app.fast_api_app.app, FastAPI)
