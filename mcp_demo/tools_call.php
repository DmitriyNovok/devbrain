<?php

$wordCount = [
    'name' => 'word_count',
    'arguments' => ['text' => 'Hello World!']
];

$deleteAll = [
    'name' => 'delete_all',
    'arguments' => []
];

function word_count(string $text): int
{
    return str_word_count($text);
}

function handle(array $call)
{
    $tools = [
        'word_count' => 'word_count'
    ];

    if (!array_key_exists($call['name'], $tools)) {
        return 'denied';
    }

    return call_user_func_array(
        $tools[$call['name']],
        $call['arguments']
    );
}

var_dump(
    handle($wordCount)
);

var_dump(
    handle($deleteAll)
);
