<?php
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');

$files = [];
foreach ($_FILES as $name => $file) {
    $files[$name] = [
        'name' => $file['name'] ?? null,
        'size' => $file['size'] ?? null,
        'error' => $file['error'] ?? null,
        'type' => $file['type'] ?? null,
    ];
}

echo json_encode([
    'request' => 'upload',
    'php_version' => PHP_VERSION,
    'php_sapi' => PHP_SAPI,
    'pid' => function_exists('getmypid') ? getmypid() : null,
    'files' => $files,
    'timestamp_utc' => gmdate('c'),
], JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . PHP_EOL;
