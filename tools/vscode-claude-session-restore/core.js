'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');

const TERMINAL_PREFIX = 'Claude: ';

function normalizePath(value, platform) {
  if (!value) {
    return '';
  }
  const plat = platform || process.platform;
  const raw = String(value);
  if (plat === 'win32') {
    return raw
      .replace(/^\\\\\?\\/, '')
      .replace(/\//g, '\\')
      .replace(/\\+$/, '')
      .toLowerCase();
  }
  const trimmed = raw.replace(/\/+$/, '');
  return trimmed || '/';
}

function isUuid(value) {
  return typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}

function parseAgentsJson(text) {
  const raw = String(text || '').trim();
  if (!raw) {
    return [];
  }
  const data = JSON.parse(raw);
  if (!Array.isArray(data)) {
    return [];
  }
  return data.filter(item => item && typeof item === 'object' && isUuid(item.sessionId));
}

function sessionsForFolder(sessions, folderPath, platform) {
  const target = normalizePath(folderPath, platform);
  if (!target) {
    return [];
  }
  return (sessions || []).filter(session => normalizePath(session.cwd, platform) === target);
}

function buildSnapshot(sessions, maxSessions) {
  const max = Number.isFinite(maxSessions) && maxSessions > 0 ? Math.floor(maxSessions) : 8;
  const seen = new Set();
  const result = [];
  for (const session of sessions || []) {
    if (!session || !isUuid(session.sessionId) || seen.has(session.sessionId)) {
      continue;
    }
    seen.add(session.sessionId);
    result.push({
      sessionId: session.sessionId,
      name: typeof session.name === 'string' ? session.name : '',
      kind: typeof session.kind === 'string' ? session.kind : '',
      status: typeof session.status === 'string' ? session.status : '',
      cwd: typeof session.cwd === 'string' ? session.cwd : '',
      startedAt: session.startedAt || null,
      savedAt: new Date().toISOString()
    });
    if (result.length >= max) {
      break;
    }
  }
  return result;
}

function shortId(sessionId) {
  return String(sessionId || '').slice(0, 8);
}

function sanitizeName(value) {
  return String(value || '')
    .replace(/[\r\n\t]+/g, ' ')
    .trim()
    .slice(0, 60);
}

function terminalName(session) {
  const name = sanitizeName(session.name) || shortId(session.sessionId);
  return TERMINAL_PREFIX + name + ' [' + shortId(session.sessionId) + ']';
}

function quoteToken(token, platform) {
  const value = String(token);
  if (!value) {
    return '""';
  }
  const plat = platform || process.platform;
  if (plat === 'win32') {
    if (!/\s/.test(value)) {
      return value;
    }
    return '"' + value.replace(/"/g, '\\"') + '"';
  }
  if (/^[A-Za-z0-9_@%+=:,./-]+$/.test(value)) {
    return value;
  }
  return "'" + value.replace(/'/g, "'\\''") + "'";
}

function buildCommand(claudeCommand, args, platform) {
  const plat = platform || process.platform;
  return [quoteToken(claudeCommand || 'claude', plat)]
    .concat((args || []).map(arg => quoteToken(arg, plat)))
    .join(' ');
}

function buildResumeCommand(claudeCommand, sessionId, extraArgs, platform) {
  if (!isUuid(sessionId)) {
    throw new Error('Invalid Claude session id');
  }
  return buildCommand(claudeCommand, ['--resume', sessionId].concat(extraArgs || []), platform);
}

function buildAttachCommand(claudeCommand, idOrName, extraArgs, platform) {
  return buildCommand(claudeCommand, ['attach', idOrName].concat(extraArgs || []), platform);
}

function isExecutableFile(candidate, platform) {
  try {
    if (!fs.statSync(candidate).isFile()) {
      return false;
    }
    if (platform === 'win32') {
      return true;
    }
    fs.accessSync(candidate, fs.constants.X_OK);
    return true;
  } catch (_) {
    return false;
  }
}

function findOnPath(command, platform) {
  const plat = platform || process.platform;
  const dirs = String(process.env.PATH || '')
    .split(path.delimiter)
    .filter(Boolean);
  const extensions =
    plat === 'win32'
      ? String(process.env.PATHEXT || '.EXE;.CMD;.BAT;.COM')
          .split(';')
          .filter(Boolean)
      : [''];
  for (const dir of dirs) {
    for (const extension of extensions) {
      const suffix =
        extension && !command.toLowerCase().endsWith(extension.toLowerCase()) ? extension : '';
      const candidate = path.join(dir, command + suffix);
      if (isExecutableFile(candidate, plat)) {
        return candidate;
      }
    }
  }
  return null;
}

function findNvmExecutable(command, platform) {
  if ((platform || process.platform) === 'win32') {
    return null;
  }
  try {
    const base = path.join(os.homedir(), '.nvm', 'versions', 'node');
    if (!fs.existsSync(base)) {
      return null;
    }
    const versions = fs.readdirSync(base).sort().reverse();
    for (const version of versions) {
      const candidate = path.join(base, version, 'bin', command);
      if (isExecutableFile(candidate, platform)) {
        return candidate;
      }
    }
  } catch (_) {
    // Fall through to the configured command.
  }
  return null;
}

function findClaudeExecutable(configured, platform) {
  const plat = platform || process.platform;
  const setting = String(configured || 'claude').trim();
  if (path.isAbsolute(setting)) {
    return setting;
  }
  if (plat === 'win32') {
    try {
      const out = execFileSync('where.exe', [setting || 'claude'], {
        encoding: 'utf8',
        timeout: 5000,
        windowsHide: true
      });
      const lines = String(out)
        .split(/\r?\n/)
        .map(line => line.trim())
        .filter(Boolean);
      for (const line of lines) {
        if (/\.exe$/i.test(line) && fs.existsSync(line)) {
          return line;
        }
        if (/\.cmd$/i.test(line)) {
          const candidate = path.join(
            path.dirname(line),
            'node_modules',
            '@anthropic-ai',
            'claude-code',
            'bin',
            'claude.exe'
          );
          if (fs.existsSync(candidate)) {
            return candidate;
          }
        }
      }
    } catch (_) {
      // Fall through to PATH lookup.
    }
  }
  if (plat !== 'win32') {
    if (setting.includes('/')) {
      const resolved = path.resolve(setting);
      if (isExecutableFile(resolved, plat)) {
        return resolved;
      }
    }
    const onPath = findOnPath(setting, plat);
    if (onPath) {
      return onPath;
    }
    const fromNvm = findNvmExecutable(setting, plat);
    if (fromNvm) {
      return fromNvm;
    }
  } else {
    const onPath = findOnPath(setting, plat);
    if (onPath) {
      return onPath;
    }
  }
  return setting;
}

function isDirectExecutable(candidate, platform) {
  const plat = platform || process.platform;
  if (!candidate || !path.isAbsolute(candidate)) {
    return false;
  }
  if (plat === 'win32') {
    return /\.exe$/i.test(candidate) && fs.existsSync(candidate);
  }
  return isExecutableFile(candidate, plat);
}

function isLiveProcess(pid, platform) {
  if (!pid) {
    return true;
  }
  const plat = platform || process.platform;
  if (plat !== 'linux') {
    try {
      process.kill(Number(pid), 0);
      return true;
    } catch (error) {
      return Boolean(error && error.code === 'EPERM');
    }
  }
  try {
    const stat = fs.readFileSync('/proc/' + pid + '/stat', 'utf8');
    const closeParen = stat.lastIndexOf(')');
    const state = closeParen >= 0 ? stat.slice(closeParen + 2).split(/\s+/)[0] : '';
    if (state === 'T' || state === 't' || state === 'Z' || state === 'X') {
      return false;
    }
    try {
      const tty = fs.readlinkSync('/proc/' + pid + '/fd/0');
      if (/\(deleted\)$/.test(tty)) {
        return false;
      }
    } catch (_) {
      return false;
    }
    return true;
  } catch (_) {
    return false;
  }
}

function filterLiveSessions(sessions, platform) {
  const plat = platform || process.platform;
  return (sessions || []).filter(session => {
    if (!session || typeof session !== 'object') {
      return false;
    }
    if (!session.pid) {
      return true;
    }
    return isLiveProcess(session.pid, plat);
  });
}

function querySessionsSync(folderPath, claudeCommand, timeoutMs) {
  const exe = findClaudeExecutable(claudeCommand);
  const timeout = timeoutMs || 8000;
  if (process.platform === 'win32' && !isDirectExecutable(exe)) {
    throw new Error('Claude Code CLI not found. Set claudeSessionRestore.claudeCommand to claude.exe.');
  }
  const output = execFileSync(exe, ['agents', '--json'], {
    cwd: folderPath,
    encoding: 'utf8',
    timeout,
    windowsHide: true
  });
  return filterLiveSessions(parseAgentsJson(output));
}

module.exports = {
  TERMINAL_PREFIX,
  normalizePath,
  isUuid,
  parseAgentsJson,
  sessionsForFolder,
  buildSnapshot,
  shortId,
  sanitizeName,
  terminalName,
  buildResumeCommand,
  buildAttachCommand,
  findClaudeExecutable,
  isDirectExecutable,
  isLiveProcess,
  filterLiveSessions,
  querySessionsSync
};
