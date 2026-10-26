function scheduler() {
    return {
        days: {},
        originalDays: {},
        state: null,
        showOtherFields: false,
        scheduleLoaded: true,
        stateLoaded: true,
        savingSchedule: false,
        scheduleSaveMessage: '',
        loadingProgressDelayMs: 1000,
        // Defaults (kept simple; schedule will be populated from server)
        defaultSlot: { time: '00:00', temp: '0' },
        defaultSlots: [ { time: '00:00', temp: '0' }, { time: '00:00', temp: '0' }, { time: '00:00', temp: '0' }, { time: '00:00', temp: '0' } ],
        defaultDays: { 'Mon': [], 'Tue': [], 'Wed': [], 'Thu': [], 'Fri': [], 'Sat': [], 'Sun': [] },
        async init() {
            const schedulePromise = this.loadSchedule();
            await this.loadState();
            await schedulePromise;
        },
        async loadSchedule() {
            const loadingTimer = setTimeout(() => {
                this.scheduleLoaded = false;
            }, this.loadingProgressDelayMs);
            try {
                const response = await fetch('/api/schedule');
                if (response.ok) {
                    this.days = await response.json();
                    this.originalDays = JSON.parse(JSON.stringify(this.days));
                } else { this.days = {}; }
            } catch (error) { console.error('Error loading schedule:', error); this.days = {}; }
            finally {
                clearTimeout(loadingTimer);
                this.scheduleLoaded = true;
            }
        },
        async loadState() {
            const loadingTimer = setTimeout(() => {
                this.stateLoaded = false;
            }, this.loadingProgressDelayMs);
            try {
                const response = await fetch('/api/state');
                if (response.ok) { this.state = await response.json(); } 
                else { this.state = null; }
            } catch (error) { console.error('Error loading state:', error); this.state = null; }
            finally {
                clearTimeout(loadingTimer);
                this.stateLoaded = true;
            }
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
        hasChanged(day, index, field) { return this.days[day]?.[index]?.[field] != this.originalDays[day]?.[index]?.[field]; },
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
            if (this.savingSchedule) return;

            this.savingSchedule = true;
            this.scheduleSaveMessage = 'Saving schedule...';
            try {
                const response = await fetch('/api/schedule', {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(this.days)
                });
                if (!response.ok) {
                    this.scheduleSaveMessage = `Could not save schedule: ${response.statusText || response.status}`;
                    return;
                }

                this.originalDays = JSON.parse(JSON.stringify(this.days));
                this.scheduleSaveMessage = 'Schedule saved.';
            } catch (error) {
                console.error('Error saving schedule:', error);
                this.scheduleSaveMessage = 'Could not save schedule. Check your connection and try again.';
            } finally {
                this.savingSchedule = false;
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
