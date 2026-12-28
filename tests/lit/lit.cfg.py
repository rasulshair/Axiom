import os
import sys

# Import the format by module name so lit worker processes can unpickle it.
sys.path.insert(0, os.path.dirname(__file__))
from quoted_paths import QuotedPathTest, shell_path

config.name = 'Axiom'
config.test_format = QuotedPathTest(True)
config.suffixes = ['.ax']
config.test_source_root = os.path.dirname(__file__)
config.test_exec_root = lit_config.params['out']
for key in ['axc','check']:
    config.substitutions.append(('%' + key, shell_path(lit_config.params[key])))
for key in ['PATH','LD_LIBRARY_PATH','ASAN_OPTIONS','UBSAN_OPTIONS','LLVM_PROFILE_FILE']:
    if key in os.environ:
        config.environment[key] = os.environ[key]
