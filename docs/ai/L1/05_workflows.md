# Workflows

1. Locate the field in the contract and identify its owner using the [code map](03_code_map.md).
2. Run `python3 scripts/generate-v3-preview.py` after editing `openapi.json`. It also copies the snapshot to `src/agora_agent/v3/openapi.json`. Check both sync and async resources and review import formatting.
3. Exercise the [HTTP tests](../../../tests/custom/test_v3_preview.py) with both saved and inline inputs. Check omission, false, zero, null, identifiers and conditional headers where relevant.
4. Update the [public guide](../../guides/v3-api-preview.md) and [design notes](../L2/agentkit-design-decisions.md). Run [verification](01_setup.md).

For cross-language changes run `ruby platform/check-sdks.rb` in the Fern config checkout with the SDK worktrees beside it. Missing operations and different success codes remain separate findings.
