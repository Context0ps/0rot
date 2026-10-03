#!/usr/bin/env python3
import os
import stat
import sys

def install_pre_commit_hook():
    hooks_dir = os.path.join(".git", "hooks")
    if not os.path.exists(hooks_dir):
        print("❌ Error: Not a git repository. Run 'git init' first.")
        return

    hook_path = os.path.join(hooks_dir, "pre-commit")

    hook_content = (
        "#!/usr/bin/env bash\n\n"
        "echo '🌀 [0(rot) Harness]: Local Agent Commit Intercepted. Testing Workspace Structural Integrity...'\n"
        "echo '-----------------------------------------------------------------------------------------'\n\n"
        "# Execute the local Python Unit and Integration Test Suite\n"
        "python3 -m unittest discover -s tests -p \"test_*.py\"\n\n"
        "TEST_STATUS=$?\n\n"
        "if [ $TEST_STATUS -ne 0 ]; then\n"
        "    echo ''\n"
        "    echo '❌ COMMIT BLOCKER: Your local AI agent or workspace modifications failed structural compilation!'\n"
        "    echo '👉 Fix the broken wiki-links or configuration schemas listed above before committing.'\n"
        "    exit 1\n"
        "fi\n\n"
        "echo '-----------------------------------------------------------------------------------------'\n"
        "echo '✅ SUCCESS: Structural integrity verified. Allowing commit payload to process.'\n"
        "exit 0\n"
    )

    with open(hook_path, "w", encoding="utf-8") as f:
        f.write(hook_content)

    # Grant POSIX execution permissions (chmod +x)
    st = os.stat(hook_path)
    os.chmod(hook_path, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    print("🚀 Local Git pre-commit sandbox hook installed successfully!")

if __name__ == "__main__":
    install_pre_commit_hook()
