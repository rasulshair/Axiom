import os
import shlex
import lit.formats
import lit.TestRunner


def shell_path(path):
    # lit replaces patterns with regex replacement strings and expands
    # percent escapes between substitutions. Protect the actual shell word.
    return shlex.quote(path).replace('\\', '\\\\').replace('%', '%%')


class QuotedPathTest(lit.formats.ShTest):
    def execute(self, test, lit_config):
        source = test.getSourcePath()
        temp_dir, temp_base = lit.TestRunner.getTempPaths(test)
        substitutions = [('%s', shell_path(source)),
                         ('%S', shell_path(os.path.dirname(source))),
                         ('%t', shell_path(temp_base + '.tmp')),
                         ('%T', shell_path(temp_dir))]
        # Override only the shell-word path substitutions before lit appends
        # its unquoted defaults. Suffixes such as %S/../../ still concatenate.
        return lit.TestRunner.executeShTest(test, lit_config, True, substitutions)
