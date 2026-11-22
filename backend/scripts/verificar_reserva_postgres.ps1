param(
    [string]$PostgresBin = 'C:/Program Files/PostgreSQL/18/bin',
    [string]$Python = './.venv-contract/Scripts/python.exe',
    [string]$Linter = './.venv-contract/Scripts/lint-imports.exe'
)

$ErrorActionPreference = 'Stop'
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$pythonPruebas = (Resolve-Path $Python).Path
$linterPruebas = (Resolve-Path $Linter).Path
$binarios = (Resolve-Path $PostgresBin).Path
Set-Location $raiz
$directorio = Join-Path $raiz ('build/postgres-pruebas-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $directorio | Out-Null
$datos = Join-Path $directorio 'data'
$log = Join-Path $directorio 'servidor.log'
$escucha = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
$escucha.Start()
$puerto = $escucha.LocalEndpoint.Port
$escucha.Stop()
$dsnAnterior = $env:TEST_POSTGRES_DSN
$iniciado = $false
try {
    & "$binarios/initdb.exe" -D $datos -U codex_test --auth=trust --no-locale -E UTF8
    if ($LASTEXITCODE -ne 0) { throw 'Fallo initdb en el directorio exclusivo de pruebas' }
    & "$binarios/pg_ctl.exe" -D $datos -l $log -o "-h 127.0.0.1 -p $puerto -c max_connections=200" -w start
    if ($LASTEXITCODE -ne 0) { throw 'Fallo el arranque del servidor aislado' }
    $iniciado = $true
    $env:TEST_POSTGRES_DSN = "host=127.0.0.1 port=$puerto dbname=postgres user=codex_test"
    & $pythonPruebas -m pytest backend/tests/ -q 2>&1 | Tee-Object -FilePath (Join-Path $directorio 'pruebas.txt')
    $resultado = $LASTEXITCODE
    & $linterPruebas --no-cache 2>&1 | Tee-Object -FilePath (Join-Path $directorio 'arquitectura.txt')
    $arquitectura = $LASTEXITCODE
    [ordered]@{
        commit_base = (& git rev-parse HEAD)
        main_conciliado = (& git rev-parse origin/main)
        fecha_utc = [DateTime]::UtcNow.ToString('o')
        python = (& $pythonPruebas --version)
        postgres = (& "$binarios/postgres.exe" --version)
        pruebas_exit_code = $resultado
        arquitectura_exit_code = $arquitectura
        aislamiento = 'Cluster nuevo en build, loopback y puerto libre; no se usan bases existentes'
        pruebas_sha256 = @(Get-ChildItem (Join-Path $raiz 'backend/tests') -Filter 'test_*.py' | ForEach-Object {
            [ordered]@{ archivo = $_.Name; sha256 = (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
        })
    } | ConvertTo-Json | Set-Content (Join-Path $directorio 'resultado.json') -Encoding UTF8
    Write-Output "Evidencia: $directorio"
    if ($resultado -ne 0 -or $arquitectura -ne 0) { throw 'La verificacion no paso' }
} finally {
    $env:TEST_POSTGRES_DSN = $dsnAnterior
    if ($iniciado) {
        & "$binarios/pg_ctl.exe" -D $datos -m fast -w stop
        if ($LASTEXITCODE -ne 0) { throw "No se pudo detener el cluster de pruebas: $datos" }
    }
}
