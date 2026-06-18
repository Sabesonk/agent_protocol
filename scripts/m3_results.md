# M3 Aegra Parity Check Results

**Overall:** ✅ PASS — Aegra primary path confirmed

- ✅ **assistant_config_round_trip**: config.configurable round-tripped (model + system_prompt + subagents)
- ✅ **run_streaming**: Received 1 SSE chunks
- ✅ **interrupt_resume**: Run paused at interrupt; resume Command accepted
- ✅ **stateless_run**: Stateless run returned result (no thread persisted)
- ✅ **factory_receives_configurable**: Factory config.configurable incl. subagents confirmed