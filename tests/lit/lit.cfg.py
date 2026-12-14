import os
import shlex
import lit.formats
config.name = 'Axiom'
config.test_format = lit.formats.ShTest(True)
config.suffixes = ['.ax']
config.test_source_root = os.path.dirname(__file__)
config.test_exec_root = lit_config.params['out']
for key in ['axc','check']:
    config.substitutions.append(('%' + key, shlex.quote(lit_config.params[key])))
for key in ['PATH','LD_LIBRARY_PATH','ASAN_OPTIONS','UBSAN_OPTIONS','LLVM_PROFILE_FILE']:
    if key in os.environ:
        config.environment[key] = os.environ[key]
