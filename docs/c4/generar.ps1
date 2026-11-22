param(
    [Parameter(Mandatory = $true)][string]$StructurizrLib,
    [Parameter(Mandatory = $true)][string]$PlantUmlJar,
    [string]$Java = 'java'
)

$ErrorActionPreference = 'Stop'
$raiz = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$dsl = Join-Path $PSScriptRoot 'workspace.dsl'
$exportacion = Join-Path $raiz 'build/c4-export'
$classpath = Join-Path (Resolve-Path $StructurizrLib).Path '*'
$plantuml = (Resolve-Path $PlantUmlJar).Path
$clase = 'com.structurizr.cli.StructurizrCliApplication'

& $Java -cp $classpath $clase validate -workspace $dsl
if ($LASTEXITCODE -ne 0) { throw 'El DSL no es valido.' }
& $Java -cp $classpath $clase export -workspace $dsl -format plantuml -output $exportacion
if ($LASTEXITCODE -ne 0) { throw 'Fallo la exportacion del DSL.' }

foreach ($vista in @('Contexto', 'Contenedores', 'Componentes', 'Reserva', 'Menu')) {
    $fuente = Join-Path $exportacion "structurizr-$vista.puml"
    & $Java '-Djava.awt.headless=true' '-DPLANTUML_LIMIT_SIZE=24000' -jar $plantuml -charset UTF-8 -tpng -failfast2 $fuente
    if ($LASTEXITCODE -ne 0) { throw "Fallo el renderizado de $vista." }
    Copy-Item -LiteralPath (Join-Path $exportacion "structurizr-$vista.png") -Destination (Join-Path $PSScriptRoot "img/$vista.png")
}
