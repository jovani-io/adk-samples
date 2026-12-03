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

"""Event-driven dispatcher agent for real-time fleet disruptions."""

import os

from google.adk.agents import LlmAgent

from .prompt import DISPATCH_AGENT_INSTRUCTION
from .tools import PROPOSE_TOOLS, READ_TOOLS

MODEL = os.getenv("LOGISTICS_MODEL", "gemini-2.5-flash")

dispatch_agent = LlmAgent(
    name="dispatch_agent",
    model=MODEL,
    description=(
        "Reacts to live fleet events (weather, closures, stock changes), "
        "finds reroutes or depot dispatches, and drafts customer updates "
        "for human approval."
    ),
    instruction=DISPATCH_AGENT_INSTRUCTION,
    tools=[*READ_TOOLS, *PROPOSE_TOOLS],
)

root_agent = dispatch_agent
