$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
Push-Location $root
try {
    $python = if (Test-Path '.venv\Scripts\python.exe') { '.\.venv\Scripts\python.exe' } else { 'python' }
    $sys = [ordered]@{
        computer = Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer, Model, TotalPhysicalMemory
        cpu = Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
        os = Get-CimInstance Win32_OperatingSystem | Select-Object Caption, Version, BuildNumber, OSArchitecture, TotalVisibleMemorySize
        kernel_file_version = (Get-Item "$env:SystemRoot\System32\ntoskrnl.exe").VersionInfo.FileVersion
        display = @(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion)
        adapters = @(Get-NetAdapter | Select-Object InterfaceDescription, Status, LinkSpeed)
        clock = 'perf_counter_ns, common Windows QPC on one host; collectives barrier-aligned outside measured steps'
        torch = (& $python -c "import torch,numpy as np,sys,json; print(json.dumps(dict(python=sys.version, torch=torch.__version__,commit=torch.version.git_version,numpy=np.__version__,gloo=torch.distributed.is_gloo_available(),cuda=torch.cuda.is_available(),timer=__import__('time').get_clock_info('perf_counter').implementation)))" | ConvertFrom-Json)
        native = 'Two processes, one PyTorch intra-op and one inter-op thread per process, Gloo/TCP, no affinity binding; FP32 eager.'
        tectonic = (& tectonic --version)
    }
    $sys | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath 'logs\environment.json' -Encoding utf8
    & $python -c "from importlib.metadata import version; print('\n'.join(k+'=='+version(k) for k in ['torch','numpy','filelock','fsspec','Jinja2','MarkupSafe','mpmath','networkx','setuptools','sympy','typing-extensions']))" | Set-Content -LiteralPath 'logs\python-packages.txt' -Encoding utf8
} finally { Pop-Location }
