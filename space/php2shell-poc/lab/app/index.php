<?php
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');

$response = [
    'request' => 'index',
    'php_version' => PHP_VERSION,
    'php_sapi' => PHP_SAPI,
    'pid' => function_exists('getmypid') ? getmypid() : null,
    'server_software' => $_SERVER['SERVER_SOFTWARE'] ?? null,
    'session_upload_progress_enabled' => ini_get('session.upload_progress.enabled'),
    'fatal_error_backtraces' => ini_get('fatal_error_backtraces'),
    'memory_limit' => ini_get('memory_limit'),
    'timestamp_utc' => gmdate('c'),
];

echo json_encode($response, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES) . PHP_EOL;
