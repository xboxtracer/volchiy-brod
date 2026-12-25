#!/usr/bin/env node
// Генератор секции [input] для godot/project.godot.
// Запуск из worktree: node godot/tools/gen_input_map.mjs
// Скрипт нужен только для сопровождения: игра дополнительно гарантирует
// действия ввода в scripts/input_actions.gd, если секция когда-то разойдётся.

import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const projectFile = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'project.godot');

const KEY = {
    W: 87, A: 65, S: 83, D: 68, J: 74, R: 82,
    SHIFT: 4194325, ESCAPE: 4194305, F3: 4194334, F5: 4194336, F9: 4194340,
};

function keyEvent(physicalKeycode) {
    const props = [
        ['resource_local_to_scene', 'false'],
        ['resource_name', '""'],
        ['device', '-1'],
        ['window_id', '0'],
        ['alt_pressed', 'false'],
        ['shift_pressed', 'false'],
        ['ctrl_pressed', 'false'],
        ['meta_pressed', 'false'],
        ['pressed', 'false'],
        ['keycode', '0'],
        ['physical_keycode', String(physicalKeycode)],
        ['key_label', '0'],
        ['unicode', '0'],
        ['location', '0'],
        ['echo', 'false'],
        ['script', 'null'],
    ];
    return `Object(InputEventKey,${props.map(([k, v]) => `"${k}":${v}`).join(',')})`;
}

function mouseLeftEvent() {
    const props = [
        ['resource_local_to_scene', 'false'],
        ['resource_name', '""'],
        ['device', '-1'],
        ['window_id', '0'],
        ['alt_pressed', 'false'],
        ['shift_pressed', 'false'],
        ['ctrl_pressed', 'false'],
        ['meta_pressed', 'false'],
        ['button_mask', '0'],
        ['position', 'Vector2(0, 0)'],
        ['global_position', 'Vector2(0, 0)'],
        ['factor', '1.0'],
        ['button_index', '1'],
        ['canceled', 'false'],
        ['pressed', 'false'],
        ['double_click', 'false'],
        ['script', 'null'],
    ];
    return `Object(InputEventMouseButton,${props.map(([k, v]) => `"${k}":${v}`).join(',')})`;
}

const actions = [
    ['move_forward', 0.2, [keyEvent(KEY.W)]],
    ['move_back', 0.2, [keyEvent(KEY.S)]],
    ['move_left', 0.2, [keyEvent(KEY.A)]],
    ['move_right', 0.2, [keyEvent(KEY.D)]],
    ['sprint', 0.2, [keyEvent(KEY.SHIFT)]],
    ['attack', 0.2, [mouseLeftEvent(), keyEvent(KEY.J)]],
    ['quick_save', 0.5, [keyEvent(KEY.F5)]],
    ['quick_load', 0.5, [keyEvent(KEY.F9)]],
    ['restart', 0.5, [keyEvent(KEY.R)]],
    ['toggle_fps', 0.5, [keyEvent(KEY.F3)]],
    ['pause', 0.5, [keyEvent(KEY.ESCAPE)]],
];

const lines = ['[input]', ''];
for (const [name, deadzone, events] of actions) {
    lines.push(`${name}={`);
    lines.push(`"deadzone": ${deadzone},`);
    lines.push('"events": [' + events.join('\n, ') + '\n]');
    lines.push('}');
    lines.push('');
}
const block = lines.join('\n');

let text = readFileSync(projectFile, 'utf8');
const marker = '; __INPUT_SECTION__';
if (text.includes(marker)) {
    text = text.replace(marker, block.trimEnd());
} else {
    const start = text.indexOf('\n[input]\n');
    if (start < 0) throw new Error('В project.godot нет ни маркера, ни секции [input]');
    const rest = text.slice(start + 1);
    const next = rest.slice('[input]\n'.length).search(/^\[[^\]]+\]/m);
    const tail = next < 0 ? '' : rest.slice('[input]\n'.length + next);
    text = text.slice(0, start) + '\n' + block + (tail ? '\n' + tail : '');
}
writeFileSync(projectFile, text, 'utf8');
console.log('input map written:', actions.map(([name]) => name).join(', '));
