import re

p = '.github/workflows/fastbuild_6.12.38.yml'
s = open(p, encoding='utf-8').read()

# 1. workflow input options: add finasu
s = s.replace("""        options:
          - 'bakasu'
          - 'sukisu'
          - 'ksunext'
          - 'ksu'
          - 'none'""",
"""        options:
          - 'bakasu'
          - 'sukisu'
          - 'ksunext'
          - 'ksu'
          - 'finasu'
          - 'none'""")

# 2. KSU install step: add finasu branch before the else
old_ksu = """          else
            echo "已选择无内置KernelSU模式，跳过KernelSU配置..."
          fi

      - name: 应用 KernelSU & SUSFS 补丁"""
new_ksu = """          elif [[ ${{ github.event.inputs.ksu_type }} == "finasu" ]]; then
            echo "正在配置 FinaSU (LyraVoid/FinaSU)..."
            curl -LSs "https://raw.githubusercontent.com/LyraVoid/FinaSU/refs/heads/dev/kernel/setup.sh" | bash -s dev
            cd ./FinaSU
            rm -rf .git
            KSU_VERSION=$(expr $(git rev-list --count HEAD 2>/dev/null || echo 12000) + 30000)
            echo "KSUVER=$KSU_VERSION" >> $GITHUB_ENV
            echo "ksuver=$KSU_VERSION" >> $GITHUB_OUTPUT
          else
            echo "已选择无内置KernelSU模式，跳过KernelSU配置..."
          fi

      - name: 应用 KernelSU & SUSFS 补丁"""
assert old_ksu in s
s = s.replace(old_ksu, new_ksu)

# 3. zip naming
s = s.replace("""          elif [[ ${{ github.event.inputs.ksu_type }} == "ksu" ]]; then
            KSU_TYPENAME="KSU"
          else
            KSU_TYPENAME="none"
          fi""",
"""          elif [[ ${{ github.event.inputs.ksu_type }} == "ksu" ]]; then
            KSU_TYPENAME="KSU"
          elif [[ ${{ github.event.inputs.ksu_type }} == "finasu" ]]; then
            KSU_TYPENAME="FinaSU"
          else
            KSU_TYPENAME="none"
          fi""")

# 4. SUSFS inline hook for finasu (inside the susfs patch step, after the 'ksu' patch block)
old_susfs = """          if [[ ${{ github.event.inputs.ksu_type }} == "ksu" ]]; then
            echo "正在为原版 KernelSU (tiann/KernelSU)添加补丁..."
            cp ./susfs4ksu/kernel_patches/KernelSU/10_enable_susfs_for_ksu.patch ./KernelSU/
            cd ./KernelSU
            patch -p1 -F 3 < 10_enable_susfs_for_ksu.patch || true
          fi"""
new_susfs = old_susfs + """
          if [[ ${{ github.event.inputs.ksu_type }} == "finasu" ]]; then
            echo "为 FinaSU 启用 SUSFS Inline 后端..."
            echo "CONFIG_KSU_HOOK_SUSFS_INLINE=y" >> ./common/arch/arm64/configs/gki_defconfig
          fi"""
assert old_susfs in s
s = s.replace(old_susfs, new_susfs)

open(p, 'w', encoding='utf-8').write(s)
print("patched OK")
