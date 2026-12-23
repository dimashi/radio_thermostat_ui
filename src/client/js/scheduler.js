function scheduler() {
    return {
        // Flags for loading state of the schedule, state, and saved schedules:
        scheduleLoaded: true,
        stateLoaded: true,
        savedSchedulesLoaded: true,
        configNameLoaded: true,

        // Loaded data:
        days: {},
        originalDays: {},
        savedSchedules: {},
        state: null,
        showOtherFields: false,

        saveAsScheduleName: '',
        
        // Flags for saving and uploading data:
        savingSchedule: false,
        savingScheduleAs: false,

        scheduleSaveMessage: '',
        savingScheduleAsMessage: '',
        loadingProgressDelayMs: 1000,
        configName: '',

        async init() {
            const schedulePromise = this.loadSchedule();
            const savedSchedulesPromise = this.loadSavedSchedules();
            const configNamePromise = this.loadConfigName();
            await this.loadState();
            await savedSchedulesPromise;
            await configNamePromise;
            await schedulePromise;
        },

        async getJson(url, loadingFlag, errorMessage) {
            const loadingTimer = setTimeout(() => {
                this[loadingFlag] = false;
            }, this.loadingProgressDelayMs);
            try {
                const response = await fetch(url);
                if (!response.ok) {
                    return { ok: false };
                } else {
                    return { ok: true, data: await response.json() };
                }
            } catch (error) {
                console.error(errorMessage, error);
                return { ok: false };
            } finally {
                clearTimeout(loadingTimer);
                this[loadingFlag] = true;
            }
        },

        async loadSchedule() {
            const result = await this.getJson(
                '/api/schedule',
                'scheduleLoaded',
                'Error loading schedule:'
            );
            if (result.ok) {
                this.days = result.data;
                this.originalDays = JSON.parse(JSON.stringify(this.days));
            } else {
                this.days = {};
            }
        },

        async loadSavedSchedules() {
            const result = await this.getJson(
                '/api/saved_schedules',
                'savedSchedulesLoaded',
                'Error loading saved schedules:'
            );
            this.savedSchedules = result.ok ? result.data : {};
        },

        async loadSavedSchedule(name) {
            const scheduleData = this.savedSchedules[name];
            if (scheduleData) {
                this.days = JSON.parse(JSON.stringify(scheduleData));
            }
        },

        async loadConfigName() {
            const result = await this.getJson(
                '/api/config_name',
                'configNameLoaded',
                'Error loading config name:'
            );
            this.configName = result.ok ? result.data : '';
        },

        getSavedScheduleName() {
            const getScheduleKey = schedule => JSON.stringify(
                Object.keys(schedule).sort().map(day => [
                    day,
                    schedule[day].map(slot => [slot.time, Number(slot.temp)])
                ])
            );
            const currentScheduleKey = getScheduleKey(this.days);
            return Object.entries(this.savedSchedules).find(
                ([, schedule]) => getScheduleKey(schedule) === currentScheduleKey
            )?.[0] ?? null;
        },

        async loadState() {
            const result = await this.getJson(
                '/api/state',
                'stateLoaded',
                'Error loading state:'
            );
            this.state = result.ok ? result.data : null;
        },

        getOriginalValue(day, index, field) {
            let value = this.originalDays[day]?.[index]?.[field] || '';
            if (value && field === 'time') {
                try {
                    value = Temporal.PlainTime.from(value).toLocaleString();
                } catch (e) {
                    // Fallback: return as-is if Temporal not available or parse fails
                }
            }
            return value; 
        },
        
        hasChanged(day, index, field) { 
            return this.days[day]?.[index]?.[field] != this.originalDays[day]?.[index]?.[field]; 
        },
        
        getThermostatToServerTimeDiff() {
            if (!this.state?.time || !this.state?.server_time) return '';
            const thermostatMinutes = this.state.time.hour * 60 + this.state.time.minute;
            const serverMinutes = this.state.server_time.hour * 60 + this.state.server_time.minute;
            let diff = Math.abs(thermostatMinutes - serverMinutes);
            if (diff > 12 * 60) diff = 24 * 60 - diff;
            return diff;
        },

        getTimeDiffClass() {
            const diff = this.getThermostatToServerTimeDiff();
            if (diff < 1) return 'time-sync-green';
            if (diff < 15) return 'time-sync-yellow';
            return 'time-sync-red';
        },

        async submitSchedule() {
            if (this.savingSchedule)
                return;

            this.savingSchedule = true;
            try {
                const response = await fetch('/api/schedule', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(this.days)
                });
                if (!response.ok) {
                    alert(`Could not send schedule: ${response.statusText || response.status}`);
                    return;
                }

                this.originalDays = JSON.parse(JSON.stringify(this.days));
            } catch (error) {
                console.error('Error saving schedule:', error);
                alert('Could not send schedule. Check your connection and try again.');
            } finally {
                this.savingSchedule = false;
            }
        },

        async saveScheduleAs() {
            if (this.savingScheduleAs)
                return;

            this.savingScheduleAs = true;
            try {
                const response = await fetch(`/api/schedule/${this.saveAsScheduleName}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(this.days)
                });
                if (!response.ok) {
                    alert(`Could not save schedule: ${response.statusText || response.status}`);
                    return;
                }

                this.originalDays = JSON.parse(JSON.stringify(this.days));
                await this.loadSavedSchedules();
            } catch (error) {
                console.error('Error saving schedule:', error);
                alert('Could not save schedule. Check your connection and try again.');
            } finally {
                this.savingScheduleAs = false;
            }
        }
    };
}

// Ensure the function is available on the global scope and log load for debugging
try {
    window.scheduler = scheduler;
    console.debug('[scheduler] loaded, type=', typeof window.scheduler);
} catch (e) {
    // In environments without window (unlikely in browser), skip
}
